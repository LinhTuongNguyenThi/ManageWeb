
import uuid

from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.db.models import Sum
from django.utils import timezone

from .models import (
    ImportJob,
    ImportFile,
    ImportBatch,
    ImportRowError,
    ImportReference,
    ImportUniqueValue,
)

from .large_import_planner import (
    plan_import_batches,
    ImportPlanningError,
)

from .large_import_reader import (
    iter_file_rows,
    iter_xlsx_rows,
)

from .large_import_mapping import (
    get_schema_by_sheet,
    get_import_schema,
    validate_import_headers,
)

from .large_import_model_validator import validate_import_row


class LargeImportPipelineError(Exception):
    """Lỗi trong quá trình điều phối nhập dữ liệu lớn."""


# ============================================================
# 1. NHẬN VÀ CHUẨN BỊ IMPORT JOB
# ============================================================

def _claim_import_job(job_id):
    """
    Khóa ImportJob trong transaction.

    Chỉ cho phép một tiến trình nhận công việc PENDING.
    """
    with transaction.atomic():
        try:
            job = (
                ImportJob.objects
                .select_for_update()
                .get(pk=job_id)
            )

        except ImportJob.DoesNotExist as exc:
            raise LargeImportPipelineError(
                f"Không tìm thấy ImportJob có ID={job_id}."
            ) from exc

        if job.status != ImportJob.Status.PENDING:
            raise LargeImportPipelineError(
                f"ImportJob #{job_id} không ở trạng thái PENDING. "
                f"Trạng thái hiện tại: {job.status}."
            )

        job.status = ImportJob.Status.VALIDATING
        job.started_at = timezone.now()
        job.completed_at = None

        job.save(update_fields=[
            "status",
            "started_at",
            "completed_at",
            "updated_at",
        ])

        return job.pk


def _mark_job_failed(job_id):
    """Đánh dấu ImportJob thất bại."""
    ImportJob.objects.filter(pk=job_id).update(
        status=ImportJob.Status.FAILED,
        completed_at=timezone.now(),
    )


def prepare_import_job(job_id, batch_size=5000):
    """
    Chuẩn bị ImportJob:

    1. Nhận công việc.
    2. Kiểm tra danh sách file.
    3. Lập kế hoạch chia batch.
    4. Tổng hợp số dòng và số batch.
    5. Chuyển job sang READY.
    """
    if batch_size <= 0:
        raise LargeImportPipelineError(
            "Batch size phải lớn hơn 0."
        )

    claimed_job_id = _claim_import_job(job_id)

    try:
        files = ImportFile.objects.filter(
            job_id=claimed_job_id
        ).order_by("id")

        total_rows = 0
        total_batches = 0
        file_count = 0

        for import_file in files:
            file_count += 1

            if import_file.status == ImportFile.Status.UPLOADED:

                result = plan_import_batches(
                    import_file_id=import_file.pk,
                    batch_size=batch_size,
                )

                total_rows += result["total_rows"]
                total_batches += result["total_batches"]

            elif import_file.status == ImportFile.Status.READY:

                total_rows += import_file.total_rows
                total_batches += import_file.batches.count()

            else:
                raise LargeImportPipelineError(
                    f"File '{import_file.original_name}' "
                    f"không thể xử lý ở trạng thái "
                    f"{import_file.status}."
                )

        if file_count == 0:
            raise LargeImportPipelineError(
                "ImportJob chưa có file dữ liệu."
            )

        ImportJob.objects.filter(
            pk=claimed_job_id
        ).update(
            total_rows=total_rows,
            processed_rows=0,
            success_rows=0,
            error_rows=0,
            status=ImportJob.Status.READY,
        )

        return {
            "job_id": claimed_job_id,
            "total_rows": total_rows,
            "total_batches": total_batches,
            "status": ImportJob.Status.READY,
        }

    except Exception as exc:

        _mark_job_failed(claimed_job_id)

        if isinstance(exc, LargeImportPipelineError):
            raise

        if isinstance(exc, ImportPlanningError):
            raise LargeImportPipelineError(
                "Không thể lập kế hoạch chia batch."
            ) from exc

        raise LargeImportPipelineError(
            "Đã xảy ra lỗi khi chuẩn bị dữ liệu nhập."
        ) from exc


# ============================================================
# 2. CÁC HÀM HỖ TRỢ
# ============================================================

def _safe_raw_data(row):
    """
    Chuyển dữ liệu nguồn thành dữ liệu có thể lưu JSON.

    Loại bỏ metadata nội bộ của reader.
    """
    result = {}

    for key, value in row.items():

        if str(key).startswith("_"):
            continue

        if value is None or isinstance(
            value, (str, int, float, bool)
        ):
            result[str(key)] = value

        elif hasattr(value, "isoformat"):
            result[str(key)] = value.isoformat()

        else:
            result[str(key)] = str(value)

    return result


def _save_row_errors(batch, row, errors):
    """Lưu các lỗi phát hiện trong một dòng."""
    if not errors:
        return

    raw_data = _safe_raw_data(row)

    ImportRowError.objects.bulk_create([
        ImportRowError(
            batch=batch,
            row_number=row.get("_row_number", 0),
            column_name=error.get("column_name", ""),
            error_code=error.get(
                "error_code",
                "INVALID_ROW",
            ),
            error_message=error.get(
                "error_message",
                "Dữ liệu không hợp lệ.",
            ),
            raw_data=raw_data,
        )
        for error in errors
    ])


def _create_customer_account(owner_data):
    """
    Tạo tài khoản khách hàng không cần xác thực email.

    Tài khoản được tạo với mật khẩu chưa thiết lập.
    Profile được tạo tự động thông qua signal của accounts.
    """
    User = get_user_model()

    username = f"kh_{uuid.uuid4().hex}"

    user = User(
        username=username,
        email=owner_data.get("email") or "",
        first_name=(owner_data.get("ho_ten") or "")[:150],
    )

    user.set_unusable_password()
    user.save()

    return user


def _validate_external_key(value):
    """
    Chuẩn hóa và kiểm tra mã tham chiếu.

    Giới hạn độ dài theo ImportReference.external_key.
    """
    if value is None:
        return None

    value = str(value).strip()

    if not value or len(value) > 255:
        return None

    return value


# ============================================================
# 3. NHẬP CHỦ NUÔI
# ============================================================

def _process_owner_row(import_file, batch, row):
    """
    Kiểm tra và tạo một chủ nuôi cùng tài khoản khách hàng.

    Mỗi dòng được xử lý trong transaction riêng.
    """
    result = validate_import_row(row, "chu_nuoi")

    external_key = _validate_external_key(
        result.get("external_key")
    )

    if not external_key:
        result["errors"].append({
            "column_name": "MaChuNuoiFile",
            "error_code": "INVALID_EXTERNAL_KEY",
            "error_message": (
                "Mã MaChuNuoiFile bị thiếu hoặc dài quá 255 ký tự."
            ),
        })

        result["is_valid"] = False

    if not result["is_valid"]:
        _save_row_errors(
            batch,
            row,
            result["errors"],
        )
        return False

    from pets.models import ChuNuoi

    try:
        with transaction.atomic():

            # Không cho phép trùng mã chủ nuôi trong cùng sheet.
            exists = ImportReference.objects.filter(
                import_file=import_file,
                sheet_name=batch.sheet_name,
                external_key=external_key,
            ).exists()

            if exists:
                raise ValueError(
                    f"Mã chủ nuôi {external_key} bị trùng trong file."
                )

            user = _create_customer_account(result["data"])

            owner = ChuNuoi.objects.create(
                profile=user.profile,
                **result["data"],
            )

            ImportReference.objects.create(
                import_file=import_file,
                sheet_name=batch.sheet_name,
                external_key=external_key,
                source_row_number=row["_row_number"],
                target_pk=owner.pk,
            )

        return True

    except (IntegrityError, ValueError) as exc:

        _save_row_errors(batch, row, [{
            "column_name": "",
            "error_code": "OWNER_CREATE_ERROR",
            "error_message": str(exc),
        }])

        return False


# ============================================================
# 4. NHẬP THÚ CƯNG
# ============================================================

def _process_pet_row(
    import_file,
    batch,
    row,
    owner_sheet_names,
):
    """
    Tạo thú cưng và liên kết với chủ nuôi.

    Quan hệ được xác định thông qua:
        MaChuNuoiFile
    """
    result = validate_import_row(row, "thu_cung")

    external_key = _validate_external_key(
        result.get("external_key")
    )

    if not external_key:
        result["errors"].append({
            "column_name": "MaThuCungFile",
            "error_code": "INVALID_EXTERNAL_KEY",
            "error_message": (
                "Mã MaThuCungFile bị thiếu hoặc dài quá 255 ký tự."
            ),
        })

        result["is_valid"] = False

    reference_value = (
        result.get("references", {}).get("chu_nuoi")
    )

    reference_key = _validate_external_key(reference_value)

    if not reference_key:
        result["errors"].append({
            "column_name": "MaChuNuoiFile",
            "error_code": "REFERENCE_MISSING",
            "error_message": (
                "Thiếu mã tham chiếu chủ nuôi."
            ),
        })

        result["is_valid"] = False

    if not result["is_valid"]:
        _save_row_errors(
            batch,
            row,
            result["errors"],
        )
        return False

    from pets.models import ThuCung

    try:
        with transaction.atomic():

            # Kiểm tra mã thú cưng trùng trong cùng sheet.
            exists = ImportReference.objects.filter(
                import_file=import_file,
                sheet_name=batch.sheet_name,
                external_key=external_key,
            ).exists()

            if exists:
                raise ValueError(
                    f"Mã thú cưng {external_key} bị trùng trong file."
                )

            # Tìm chủ nuôi từ các sheet chủ nuôi thực tế.
            owner_reference = ImportReference.objects.filter(
                import_file=import_file,
                sheet_name__in=owner_sheet_names,
                external_key=reference_key,
                target_pk__isnull=False,
            ).first()

            if owner_reference is None:
                raise ValueError(
                    f"Không tìm thấy chủ nuôi có mã {reference_key}."
                )

            pet = ThuCung.objects.create(
                chu_nuoi_id=owner_reference.target_pk,
                **result["data"],
            )

            # Lưu mã tham chiếu thú cưng.
            ImportReference.objects.create(
                import_file=import_file,
                sheet_name=batch.sheet_name,
                external_key=external_key,
                source_row_number=row["_row_number"],
                target_pk=pet.pk,
            )

        return True

    except (IntegrityError, ValueError) as exc:

        _save_row_errors(batch, row, [{
            "column_name": "MaChuNuoiFile",
            "error_code": "PET_CREATE_ERROR",
            "error_message": str(exc),
        }])

        return False


# ============================================================
# 5. XỬ LÝ BATCH
# ============================================================

def _process_batch(
    import_file,
    batch,
    rows,
    entity,
    owner_sheet_names=None,
):
    """
    Xử lý một batch.

    Mỗi dòng có transaction riêng.
    Lỗi dữ liệu của một dòng không làm dừng batch.
    """
    batch.status = ImportBatch.Status.RUNNING
    batch.started_at = timezone.now()

    batch.save(update_fields=[
        "status",
        "started_at",
    ])

    success_count = 0
    error_count = 0

    try:

        for row in rows:

            if entity == "chu_nuoi":

                success = _process_owner_row(
                    import_file,
                    batch,
                    row,
                )

            elif entity == "thu_cung":

                success = _process_pet_row(
                    import_file,
                    batch,
                    row,
                    owner_sheet_names or [],
                )

            else:
                raise LargeImportPipelineError(
                    f"Entity không được hỗ trợ: {entity}."
                )

            if success:
                success_count += 1
            else:
                error_count += 1

        # Hoàn tất batch.
        batch.total_rows = len(rows)
        batch.success_rows = success_count
        batch.error_rows = error_count
        batch.status = ImportBatch.Status.COMPLETED
        batch.completed_at = timezone.now()

        batch.save(update_fields=[
            "total_rows",
            "success_rows",
            "error_rows",
            "status",
            "completed_at",
        ])

        # Cập nhật tiến độ file.
        file_processed = (
            ImportBatch.objects
            .filter(
                import_file=import_file,
                status=ImportBatch.Status.COMPLETED,
            )
            .aggregate(total=Sum("total_rows"))["total"]
            or 0
        )

        ImportFile.objects.filter(
            pk=import_file.pk
        ).update(
            processed_rows=file_processed
        )

        # Cập nhật tiến độ toàn bộ job.
        ImportJob.objects.filter(
            pk=import_file.job_id
        ).update(
            processed_rows=models_sum_processed(
                import_file.job_id
            ),
            success_rows=models_sum_success(
                import_file.job_id
            ),
            error_rows=models_sum_errors(
                import_file.job_id
            ),
        )

        return success_count, error_count

    except Exception:

        batch.status = ImportBatch.Status.FAILED
        batch.completed_at = timezone.now()

        batch.save(update_fields=[
            "status",
            "completed_at",
        ])

        raise


# ============================================================
# 6. TÍNH TỔNG TIẾN ĐỘ
# ============================================================

def models_sum_processed(job_id):
    """Tổng số dòng thuộc các batch đã hoàn thành."""
    return (
        ImportBatch.objects
        .filter(
            import_file__job_id=job_id,
            status=ImportBatch.Status.COMPLETED,
        )
        .aggregate(total=Sum("total_rows"))["total"]
        or 0
    )


def models_sum_success(job_id):
    """Tổng số dòng nhập thành công."""
    return (
        ImportBatch.objects
        .filter(
            import_file__job_id=job_id,
            status=ImportBatch.Status.COMPLETED,
        )
        .aggregate(total=Sum("success_rows"))["total"]
        or 0
    )


def models_sum_errors(job_id):
    """Tổng số dòng nhập thất bại do lỗi dữ liệu."""
    return (
        ImportBatch.objects
        .filter(
            import_file__job_id=job_id,
            status=ImportBatch.Status.COMPLETED,
        )
        .aggregate(total=Sum("error_rows"))["total"]
        or 0
    )


# ============================================================
# 7. XÁC ĐỊNH CÁC SHEET CHỦ NUÔI
# ============================================================

def _get_owner_sheet_names(import_file):
    """
    Lấy tên thực tế của các sheet chủ nuôi trong file.

    Không mặc định tên sheet phải là CHU_NUOI.
    """
    sheet_names = (
        ImportBatch.objects
        .filter(import_file=import_file)
        .values_list("sheet_name", flat=True)
        .distinct()
    )

    owner_sheet_names = []

    for sheet_name in sheet_names:

        schema = get_schema_by_sheet(sheet_name)

        if schema and schema["entity"] == "chu_nuoi":
            owner_sheet_names.append(sheet_name)

    return owner_sheet_names


# ============================================================
# 8. ĐỌC VÀ XỬ LÝ THEO SHEET
# ============================================================

def _process_sheet(
    import_file,
    sheet_name,
    entity,
    owner_sheet_names=None,
):
    """
    Đọc tuần tự từng dòng và phân phối cho các batch.

    Mỗi batch chỉ giữ tối đa batch.total_rows dòng trong RAM.
    """
    batches = list(
        ImportBatch.objects.filter(
            import_file=import_file,
            sheet_name=sheet_name,
            status=ImportBatch.Status.PENDING,
        ).order_by("batch_number")
    )

    if not batches:
        return

    if owner_sheet_names is None:
        owner_sheet_names = _get_owner_sheet_names(
            import_file
        )

    # Mở file riêng cho từng sheet.
    with import_file.file.open("rb") as source:

        if import_file.file_format == "XLSX":

            reader = iter_xlsx_rows(
                source,
                sheet_name=sheet_name,
            )

        else:

            reader = iter_file_rows(
                source,
                import_file.file_format,
            )

        try:
            iterator = iter(reader)

            for batch in batches:

                rows = []

                for _ in range(batch.total_rows):

                    try:
                        rows.append(next(iterator))

                    except StopIteration as exc:
                        raise LargeImportPipelineError(
                            f"Dữ liệu file '{import_file.original_name}' "
                            f"không khớp kế hoạch batch "
                            f"{batch.batch_number}."
                        ) from exc

                _process_batch(
                    import_file,
                    batch,
                    rows,
                    entity,
                    owner_sheet_names,
                )

        finally:
            close_reader = getattr(reader, "close", None)

            if callable(close_reader):
                close_reader()


# ============================================================
# 9. XÁC ĐỊNH ENTITY CỦA FILE CSV
# ============================================================

def _get_csv_entity(import_file):
    """
    CSV hiện tại chỉ hỗ trợ nhập chủ nuôi.

    Việc xác định entity dựa trên validate_import_headers,
    không yêu cầu tất cả alias phải xuất hiện trong file.
    """
    with import_file.file.open("rb") as source:

        reader = iter_file_rows(
            source,
            "CSV",
        )

        try:
            first_row = next(reader, None)

        finally:
            close_reader = getattr(reader, "close", None)

            if callable(close_reader):
                close_reader()

    if first_row is None:
        raise LargeImportPipelineError(
            "File CSV không có dữ liệu."
        )

    headers = [
        key
        for key in first_row.keys()
        if not str(key).startswith("_")
    ]

    result = validate_import_headers(
        headers,
        "chu_nuoi",
    )

    if not result["is_valid"]:
        raise LargeImportPipelineError(
            "Header CSV không hợp lệ: "
            + "; ".join(result["errors"])
        )

    return "chu_nuoi"


# ============================================================
# 10. XỬ LÝ MỘT IMPORT FILE
# ============================================================

def _process_import_file(import_file):
    """
    Xử lý một file.

    Với XLSX:
        - Nhập toàn bộ sheet chủ nuôi trước.
        - Sau đó nhập các sheet thú cưng.

    Với CSV:
        - Chỉ nhập chủ nuôi.
    """
    import_file.status = ImportFile.Status.RUNNING

    import_file.save(update_fields=[
        "status",
        "updated_at",
    ])

    if import_file.file_format == "CSV":

        entity = _get_csv_entity(import_file)

        _process_sheet(
            import_file,
            "",
            entity,
            owner_sheet_names=[],
        )

    elif import_file.file_format == "XLSX":

        sheet_names = list(
            ImportBatch.objects.filter(
                import_file=import_file,
                status=ImportBatch.Status.PENDING,
            )
            .values_list("sheet_name", flat=True)
            .distinct()
        )

        ordered_sheets = []

        for sheet_name in sheet_names:

            schema = get_schema_by_sheet(sheet_name)

            if schema is None:
                continue

            entity = schema["entity"]

            if entity not in ("chu_nuoi", "thu_cung"):
                continue

            priority = (
                0 if entity == "chu_nuoi" else 1
            )

            ordered_sheets.append((
                priority,
                sheet_name,
                entity,
            ))

        ordered_sheets.sort(
            key=lambda item: item[0]
        )

        owner_sheet_names = _get_owner_sheet_names(
            import_file
        )

        for _, sheet_name, entity in ordered_sheets:

            _process_sheet(
                import_file,
                sheet_name,
                entity,
                owner_sheet_names,
            )

    else:
        raise LargeImportPipelineError(
            f"Định dạng file không được hỗ trợ: "
            f"{import_file.file_format}."
        )

    # Kiểm tra batch chưa xử lý.
    if ImportBatch.objects.filter(
        import_file=import_file,
        status=ImportBatch.Status.PENDING,
    ).exists():

        raise LargeImportPipelineError(
            f"File '{import_file.original_name}' "
            "còn batch chưa được xử lý."
        )

    # Kiểm tra batch thất bại.
    if ImportBatch.objects.filter(
        import_file=import_file,
        status=ImportBatch.Status.FAILED,
    ).exists():

        raise LargeImportPipelineError(
            f"File '{import_file.original_name}' "
            "có batch thất bại."
        )

    import_file.status = ImportFile.Status.COMPLETED

    import_file.save(update_fields=[
        "status",
        "updated_at",
    ])


# ============================================================
# 11. THỰC THI IMPORT JOB
# ============================================================

def run_import_job(job_id):
    """
    Thực thi ImportJob đã được chuẩn bị.

    Điều kiện:
        ImportJob.status == READY

    Quy trình:
        1. Khóa và nhận job.
        2. Kiểm tra tất cả file.
        3. Xóa dữ liệu tham chiếu cũ của job.
        4. Xử lý lần lượt từng file.
        5. Tổng hợp kết quả.
        6. Chuyển job sang COMPLETED hoặc FAILED.
    """

    # --------------------------------------------------------
    # 1. NHẬN JOB
    # --------------------------------------------------------

    with transaction.atomic():

        try:
            job = (
                ImportJob.objects
                .select_for_update()
                .get(pk=job_id)
            )

        except ImportJob.DoesNotExist as exc:
            raise LargeImportPipelineError(
                f"Không tìm thấy ImportJob #{job_id}."
            ) from exc

        if job.status != ImportJob.Status.READY:
            raise LargeImportPipelineError(
                f"ImportJob #{job_id} không ở trạng thái READY. "
                f"Trạng thái hiện tại: {job.status}."
            )

        job.status = ImportJob.Status.RUNNING

        job.save(update_fields=[
            "status",
            "updated_at",
        ])

    try:

        # ----------------------------------------------------
        # 2. KIỂM TRA TẤT CẢ FILE
        # ----------------------------------------------------

        files = ImportFile.objects.filter(
            job_id=job_id
        ).order_by("id")

        if not files.exists():
            raise LargeImportPipelineError(
                "ImportJob không có file dữ liệu."
            )

        for import_file in files:

            if import_file.status != ImportFile.Status.READY:
                raise LargeImportPipelineError(
                    f"File '{import_file.original_name}' "
                    f"không ở trạng thái READY."
                )

            if not import_file.batches.exists():
                raise LargeImportPipelineError(
                    f"File '{import_file.original_name}' "
                    "chưa có kế hoạch chia batch."
                )

        # ----------------------------------------------------
        # 3. XÓA DỮ LIỆU THAM CHIẾU CŨ
        # ----------------------------------------------------

        ImportUniqueValue.objects.filter(
            import_file__job_id=job_id
        ).delete()

        ImportReference.objects.filter(
            import_file__job_id=job_id
        ).delete()

        # ----------------------------------------------------
        # 4. XỬ LÝ TỪNG FILE
        # ----------------------------------------------------

        for import_file in files:
            _process_import_file(import_file)

        # ----------------------------------------------------
        # 5. TỔNG HỢP KẾT QUẢ
        # ----------------------------------------------------

        job.refresh_from_db()

        job.processed_rows = models_sum_processed(job_id)
        job.success_rows = models_sum_success(job_id)
        job.error_rows = models_sum_errors(job_id)

        job.status = ImportJob.Status.COMPLETED
        job.completed_at = timezone.now()

        job.save(update_fields=[
            "processed_rows",
            "success_rows",
            "error_rows",
            "status",
            "completed_at",
            "updated_at",
        ])

        return {
            "job_id": job_id,
            "status": job.status,
            "total_rows": job.total_rows,
            "processed_rows": job.processed_rows,
            "success_rows": job.success_rows,
            "error_rows": job.error_rows,
        }

    except Exception as exc:

        _mark_job_failed(job_id)

        if isinstance(exc, LargeImportPipelineError):
            raise

        raise LargeImportPipelineError(
            "Có lỗi xảy ra trong quá trình thực thi nhập dữ liệu."
        ) from exc
