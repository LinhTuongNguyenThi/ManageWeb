
import hashlib
import logging
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count
from django.http import FileResponse, HttpResponseForbidden
from django.shortcuts import redirect, render, get_object_or_404
from django.views.decorators.http import require_POST

from .models import (
    ImportJob,
    ImportFile,
    ImportBatch,
    ImportRowError,
    ImportReference,
    ImportUniqueValue,
)

from .large_import_pipeline import (
    prepare_import_job,
    run_import_job,
)


logger = logging.getLogger(__name__)


# =====================================================
# 1. CẤU HÌNH
# =====================================================

MAX_LARGE_IMPORT_FILE_SIZE = 1024 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".csv": "CSV",
    ".xlsx": "XLSX",
}

HASH_CHUNK_SIZE = 8 * 1024 * 1024
PAGE_SIZE = 50


# =====================================================
# 2. KIỂM TRA QUYỀN
# =====================================================

def _can_import_data(user):
    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    try:
        return user.profile.role in ["ADMIN", "RECEPTIONIST"]
    except Exception:
        return False


def _check_permission(request):
    if not _can_import_data(request.user):
        return HttpResponseForbidden(
            "Bạn không có quyền truy cập chức năng nhập dữ liệu."
        )

    return None


# =====================================================
# 3. HÀM HỖ TRỢ
# =====================================================

def _calculate_sha256(uploaded_file):
    digest = hashlib.sha256()

    uploaded_file.seek(0)

    for chunk in uploaded_file.chunks(
        chunk_size=HASH_CHUNK_SIZE
    ):
        digest.update(chunk)

    uploaded_file.seek(0)

    return digest.hexdigest()


def _paginate(request, queryset, page_size=PAGE_SIZE):
    paginator = Paginator(queryset, page_size)
    return paginator.get_page(request.GET.get("page"))


def _get_job_or_404(job_id):
    return get_object_or_404(
        ImportJob.objects.select_related("created_by"),
        pk=job_id,
    )


def _get_file_or_404(file_id):
    return get_object_or_404(
        ImportFile.objects.select_related(
            "job",
            "job__created_by",
        ),
        pk=file_id,
    )


# =====================================================
# 4. TẢI FILE VÀ TẠO ĐỢT NHẬP
# =====================================================

@login_required
@require_POST
def upload_large_import_view(request):
    """
    Tạo một ImportJob và lưu một hoặc nhiều file CSV/XLSX.

    Chưa lập batch và chưa ghi dữ liệu vào bảng nghiệp vụ.
    """

    denied = _check_permission(request)

    if denied:
        return denied

    uploaded_files = request.FILES.getlist("large_import_files")

    # Tương thích với form upload cũ chỉ có một file.
    if not uploaded_files:
        single_file = request.FILES.get("large_import_file")

        if single_file:
            uploaded_files = [single_file]

    if not uploaded_files:
        messages.error(request, "Vui lòng chọn ít nhất một file.")
        return redirect("data_import:dashboard")

    prepared_files = []
    total_size = 0

    try:
        for uploaded_file in uploaded_files:
            original_name = Path(uploaded_file.name).name
            extension = Path(original_name).suffix.lower()

            if extension not in ALLOWED_EXTENSIONS:
                raise ValidationError(
                    f"File {original_name}: chỉ chấp nhận CSV hoặc XLSX."
                )

            if uploaded_file.size <= 0:
                raise ValidationError(
                    f"File {original_name} đang trống."
                )

            if uploaded_file.size > MAX_LARGE_IMPORT_FILE_SIZE:
                raise ValidationError(
                    f"File {original_name} vượt quá giới hạn 1GB."
                )

            sha256 = _calculate_sha256(uploaded_file)

            prepared_files.append({
                "uploaded_file": uploaded_file,
                "original_name": original_name,
                "file_format": ALLOWED_EXTENSIONS[extension],
                "file_size": uploaded_file.size,
                "sha256": sha256,
            })

            total_size += uploaded_file.size

        job_name = (
            request.POST.get("job_name", "").strip()
            or f"Đợt nhập dữ liệu - {prepared_files[0]['original_name']}"
        )

        with transaction.atomic():
            job = ImportJob.objects.create(
                name=job_name,
                created_by=request.user,
                status=ImportJob.Status.PENDING,
                configuration={
                    "source": "web_upload",
                    "file_count": len(prepared_files),
                    "total_file_size": total_size,
                },
            )

            for item in prepared_files:
                import_file = ImportFile(
                    job=job,
                    original_name=item["original_name"],
                    file_format=item["file_format"],
                    file_size=item["file_size"],
                    sha256=item["sha256"],
                    status=ImportFile.Status.UPLOADED,
                )

                import_file.file.save(
                    item["original_name"],
                    item["uploaded_file"],
                    save=True,
                )

        messages.success(
            request,
            (
                f"Đã tạo đợt nhập #{job.pk} với "
                f"{len(prepared_files)} file."
            ),
        )

        logger.info(
            "Large import created: job_id=%s user_id=%s files=%s",
            job.pk,
            request.user.pk,
            len(prepared_files),
        )

        return redirect(
            "data_import:large_import_job_detail",
            job_id=job.pk,
        )

    except ValidationError as error:
        messages.error(
            request,
            "Không thể tải file: " + "; ".join(error.messages),
        )

    except Exception:
        logger.exception("Unexpected large import upload error.")

        messages.error(
            request,
            "Đã xảy ra lỗi khi tiếp nhận file. Vui lòng thử lại.",
        )

    return redirect("data_import:dashboard")


# =====================================================
# 5. DASHBOARD DANH SÁCH ĐỢT NHẬP
# =====================================================

@login_required
def large_import_jobs_view(request):
    denied = _check_permission(request)

    if denied:
        return denied

    jobs = (
        ImportJob.objects
        .select_related("created_by")
        .annotate(file_count=Count("files", distinct=True))
        .order_by("-created_at")
    )

    status = request.GET.get("status", "").strip()

    if status:
        valid_statuses = [
            value for value, label in ImportJob.Status.choices
        ]

        if status in valid_statuses:
            jobs = jobs.filter(status=status)

    keyword = request.GET.get("q", "").strip()

    if keyword:
        jobs = jobs.filter(name__icontains=keyword)

    page_obj = _paginate(request, jobs)

    return render(
        request,
        "data_import/large_import_jobs.html",
        {
            "jobs": page_obj,
            "page_obj": page_obj,
            "status_choices": ImportJob.Status.choices,
            "selected_status": status,
            "keyword": keyword,
        },
    )


# =====================================================
# 6. CHI TIẾT ĐỢT NHẬP VÀ BÁO CÁO
# =====================================================

@login_required
def large_import_job_detail_view(request, job_id, report=False):
    denied = _check_permission(request)

    if denied:
        return denied

    job = _get_job_or_404(job_id)

    files = (
        job.files
        .annotate(
            batch_count=Count("batches", distinct=True),
            reference_count=Count("references", distinct=True),
            unique_value_count=Count("unique_values", distinct=True),
        )
        .order_by("id")
    )

    return render(
        request,
        "data_import/large_import_job_detail.html",
        {
            "job": job,
            "files": files,
            "is_report": (
                report or request.GET.get("report") == "1"
            ),
        },
    )


# =====================================================
# 7. CHUẨN BỊ DỮ LIỆU VÀ LẬP BATCH
# =====================================================

@login_required
@require_POST
def prepare_large_import_job_view(request, job_id):
    denied = _check_permission(request)

    if denied:
        return denied

    job = _get_job_or_404(job_id)

    try:
        prepare_import_job(job.pk)

        messages.success(
            request,
            "Đã hoàn tất kiểm tra dữ liệu và chuẩn bị các batch.",
        )

    except Exception as error:
        logger.exception(
            "Could not prepare import job: job_id=%s",
            job.pk,
        )

        messages.error(
            request,
            f"Không thể chuẩn bị đợt nhập: {error}",
        )

    return redirect(
        "data_import:large_import_job_detail",
        job_id=job.pk,
    )


# =====================================================
# 8. CHẠY NHẬP DỮ LIỆU
# =====================================================

@login_required
@require_POST
def run_large_import_job_view(request, job_id):
    denied = _check_permission(request)

    if denied:
        return denied

    job = _get_job_or_404(job_id)

    try:
        run_import_job(job.pk)

        messages.success(
            request,
            "Đã hoàn thành quá trình nhập dữ liệu.",
        )

    except Exception as error:
        logger.exception(
            "Could not run import job: job_id=%s",
            job.pk,
        )

        messages.error(
            request,
            f"Quá trình nhập dữ liệu gặp lỗi: {error}",
        )

    return redirect(
        "data_import:large_import_job_detail",
        job_id=job.pk,
    )


# =====================================================
# 9. CHI TIẾT FILE
# =====================================================

@login_required
def large_import_file_detail_view(request, file_id):
    denied = _check_permission(request)

    if denied:
        return denied

    import_file = _get_file_or_404(file_id)

    batches = import_file.batches.all().order_by(
        "sheet_name",
        "batch_number",
    )

    context = {
        "import_file": import_file,
        "batches": batches,
        "batch_count": batches.count(),
        "reference_count": import_file.references.count(),
        "unique_value_count": import_file.unique_values.count(),
        "error_count": ImportRowError.objects.filter(
            batch__import_file=import_file
        ).count(),
    }

    return render(
        request,
        "data_import/large_import_file_detail.html",
        context,
    )


# =====================================================
# 10. TẢI FILE ĐÃ NHẬP LÊN
# =====================================================

@login_required
def download_large_import_file_view(request, file_id):
    denied = _check_permission(request)

    if denied:
        return denied

    import_file = _get_file_or_404(file_id)

    if not import_file.file:
        messages.error(request, "Không tìm thấy file.")
        return redirect(
            "data_import:large_import_file_detail",
            file_id=file_id,
        )

    try:
        file_handle = import_file.file.open("rb")

        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=import_file.original_name,
        )

    except (OSError, ValueError):
        logger.exception(
            "Could not open import file: file_id=%s",
            file_id,
        )

        messages.error(request, "Không thể tải file.")
        return redirect(
            "data_import:large_import_file_detail",
            file_id=file_id,
        )


# =====================================================
# 11. DANH SÁCH BATCH
# =====================================================

@login_required
def large_import_batches_view(request, file_id):
    denied = _check_permission(request)

    if denied:
        return denied

    import_file = _get_file_or_404(file_id)

    batches = (
        ImportBatch.objects
        .filter(import_file=import_file)
        .order_by("sheet_name", "batch_number")
    )

    page_obj = _paginate(request, batches)

    return render(
        request,
        "data_import/large_import_batches.html",
        {
            "import_file": import_file,
            "page_obj": page_obj,
        },
    )


# =====================================================
# 12. CHI TIẾT LỖI CỦA BATCH
# =====================================================

@login_required
def large_import_batch_errors_view(request, batch_id):
    denied = _check_permission(request)

    if denied:
        return denied

    batch = get_object_or_404(
        ImportBatch.objects.select_related(
            "import_file",
            "import_file__job",
        ),
        pk=batch_id,
    )

    errors = (
        ImportRowError.objects
        .filter(batch=batch)
        .order_by("row_number", "id")
    )

    keyword = request.GET.get("q", "").strip()

    if keyword:
        errors = errors.filter(
            error_message__icontains=keyword
        )

    page_obj = _paginate(request, errors)

    return render(
        request,
        "data_import/large_import_batch_errors.html",
        {
            "batch": batch,
            "page_obj": page_obj,
            "keyword": keyword,
        },
    )


# =====================================================
# 13. TRA CỨU MÃ THAM CHIẾU
# =====================================================

@login_required
def large_import_references_view(request, file_id):
    denied = _check_permission(request)

    if denied:
        return denied

    import_file = _get_file_or_404(file_id)

    references = (
        ImportReference.objects
        .filter(import_file=import_file)
        .order_by("sheet_name", "external_key")
    )

    sheet_name = request.GET.get("sheet", "").strip()
    keyword = request.GET.get("q", "").strip()

    if sheet_name:
        references = references.filter(sheet_name=sheet_name)

    if keyword:
        references = references.filter(
            external_key__icontains=keyword
        )

    page_obj = _paginate(request, references)

    sheet_names = (
        ImportReference.objects
        .filter(import_file=import_file)
        .values_list("sheet_name", flat=True)
        .distinct()
        .order_by("sheet_name")
    )

    return render(
        request,
        "data_import/large_import_references.html",
        {
            "import_file": import_file,
            "page_obj": page_obj,
            "sheet_names": sheet_names,
            "selected_sheet": sheet_name,
            "keyword": keyword,
        },
    )


# =====================================================
# 14. KIỂM TRA GIÁ TRỊ TRÙNG
# =====================================================

@login_required
def large_import_duplicates_view(request, file_id):
    denied = _check_permission(request)

    if denied:
        return denied

    import_file = _get_file_or_404(file_id)

    duplicate_groups = (
        ImportUniqueValue.objects
        .filter(import_file=import_file)
        .values(
            "entity",
            "field_name",
            "normalized_value",
        )
        .annotate(
            duplicate_count=Count("id"),
        )
        .filter(duplicate_count__gt=1)
        .order_by(
            "entity",
            "field_name",
            "normalized_value",
        )
    )

    entity = request.GET.get("entity", "").strip()
    field_name = request.GET.get("field", "").strip()
    value = request.GET.get("value", "").strip()

    selected_rows = None

    if entity and field_name and value:
        selected_rows = (
            ImportUniqueValue.objects
            .filter(
                import_file=import_file,
                entity=entity,
                field_name=field_name,
                normalized_value=value,
            )
            .order_by("source_row_number")
        )

    page_obj = _paginate(request, duplicate_groups)

    return render(
        request,
        "data_import/large_import_duplicates.html",
        {
            "import_file": import_file,
            "page_obj": page_obj,
            "selected_entity": entity,
            "selected_field": field_name,
            "selected_value": value,
            "selected_rows": selected_rows,
        },
    )
