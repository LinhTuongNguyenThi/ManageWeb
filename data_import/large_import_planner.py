
from .models import ImportBatch, ImportFile
from .large_import_reader import DEFAULT_BATCH_SIZE, iter_file_rows


MAX_BATCH_RECORDS_PER_INSERT = 500


class ImportPlanningError(Exception):
    """Lỗi trong quá trình lập kế hoạch chia lô dữ liệu."""


def _create_batch_record(import_file, sheet_name, batch_number, rows):
    """
    Tạo một bản ghi ImportBatch từ danh sách các dòng dữ liệu.
    """
    return ImportBatch(
        import_file=import_file,
        sheet_name=sheet_name,
        batch_number=batch_number,
        start_row=rows[0]["_row_number"],
        end_row=rows[-1]["_row_number"],
        total_rows=len(rows),
        status=ImportBatch.Status.PENDING,
    )


def _flush_batch_records(import_file, records):
    """
    Ghi danh sách các lô vào PostgreSQL theo từng đợt.
    """
    if not records:
        return

    ImportBatch.objects.bulk_create(
        records,
        batch_size=MAX_BATCH_RECORDS_PER_INSERT,
    )


def plan_import_batches(import_file_id, batch_size=DEFAULT_BATCH_SIZE):
    """
    Đọc file theo luồng và chia dữ liệu thành các lô.

    Không tải toàn bộ dữ liệu của file vào RAM.

    Kết quả trả về:
    - file_id
    - total_rows
    - total_batches
    - status
    """

    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0.")

    try:
        import_file = ImportFile.objects.get(pk=import_file_id)
    except ImportFile.DoesNotExist as exc:
        raise ImportPlanningError(
            "Không tìm thấy file nhập dữ liệu."
        ) from exc

    # Không lập kế hoạch lại nếu đã có lô bắt đầu xử lý.
    has_started_batch = (
        ImportBatch.objects
        .filter(import_file=import_file)
        .exclude(status=ImportBatch.Status.PENDING)
        .exists()
    )

    if has_started_batch:
        raise ImportPlanningError(
            "File đã bắt đầu xử lý, không thể lập kế hoạch lại."
        )

    # Xóa các lô chờ cũ để lập kế hoạch mới.
    ImportBatch.objects.filter(
        import_file=import_file,
        status=ImportBatch.Status.PENDING,
    ).delete()

    # Cập nhật trạng thái file.
    import_file.status = ImportFile.Status.VALIDATING
    import_file.total_rows = 0
    import_file.processed_rows = 0

    import_file.save(
        update_fields=[
            "status",
            "total_rows",
            "processed_rows",
            "updated_at",
        ]
    )

    total_rows = 0
    total_batches = 0

    batch_records = []
    current_rows = []

    current_sheet = None
    batch_number = 0

    try:
        # Mở file và đọc tuần tự.
        with import_file.file.open("rb") as source:

            rows = iter_file_rows(
                source,
                import_file.file_format,
            )

            for row in rows:

                sheet_name = row["_sheet_name"]

                # Nếu chuyển sang sheet mới,
                # phải hoàn tất lô còn lại của sheet cũ.
                if current_sheet is None:
                    current_sheet = sheet_name

                elif sheet_name != current_sheet:

                    if current_rows:
                        batch_number += 1

                        batch_records.append(
                            _create_batch_record(
                                import_file,
                                current_sheet,
                                batch_number,
                                current_rows,
                            )
                        )

                        total_batches += 1
                        current_rows = []

                    current_sheet = sheet_name
                    batch_number = 0

                # Thêm dòng dữ liệu vào lô hiện tại.
                current_rows.append(row)
                total_rows += 1

                # Khi đủ số dòng thì tạo một lô.
                if len(current_rows) >= batch_size:

                    batch_number += 1

                    batch_records.append(
                        _create_batch_record(
                            import_file,
                            current_sheet,
                            batch_number,
                            current_rows,
                        )
                    )

                    # Đếm số lô đầy đủ.
                    total_batches += 1

                    current_rows = []

                # Ghi tối đa 500 bản ghi ImportBatch mỗi lần.
                if len(batch_records) >= MAX_BATCH_RECORDS_PER_INSERT:

                    _flush_batch_records(
                        import_file,
                        batch_records,
                    )

                    batch_records = []

            # Xử lý lô cuối cùng nếu chưa đủ batch_size.
            if current_rows:

                batch_number += 1

                batch_records.append(
                    _create_batch_record(
                        import_file,
                        current_sheet,
                        batch_number,
                        current_rows,
                    )
                )

                total_batches += 1

            # Ghi các bản ghi ImportBatch còn lại.
            if batch_records:

                _flush_batch_records(
                    import_file,
                    batch_records,
                )

        # Hoàn tất lập kế hoạch.
        import_file.total_rows = total_rows
        import_file.status = ImportFile.Status.READY

        import_file.save(
            update_fields=[
                "total_rows",
                "status",
                "updated_at",
            ]
        )

        return {
            "file_id": import_file.pk,
            "total_rows": total_rows,
            "total_batches": total_batches,
            "status": import_file.status,
        }

    except Exception as exc:

        # Đánh dấu file thất bại.
        import_file.status = ImportFile.Status.FAILED

        import_file.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

        # Xóa các lô đang chờ nếu lập kế hoạch thất bại.
        ImportBatch.objects.filter(
            import_file=import_file,
            status=ImportBatch.Status.PENDING,
        ).delete()

        raise ImportPlanningError(
            "Không thể lập kế hoạch nhập file. "
            "Vui lòng kiểm tra định dạng và nội dung file."
        ) from exc
