
from django.db import transaction

from .models import ImportReference, ImportRowError


DEFAULT_RELATION_BATCH_SIZE = 5000
MAX_REFERENCE_LENGTH = 255


class ImportRelationError(Exception):
    """Lỗi trong quá trình kiểm tra quan hệ giữa các sheet."""


def _normalize_key(value):
    """
    Chuẩn hóa mã tham chiếu thành chuỗi.

    Không tự động chuyển chữ hoa/thường vì mã tham chiếu
    có thể phân biệt chữ hoa và chữ thường.
    """
    if value is None:
        return ""

    return str(value).strip()


def _save_relation_errors(import_batch, errors):
    """
    Lưu lỗi quan hệ theo từng đợt nhỏ.
    """
    if not errors:
        return 0

    records = [
        ImportRowError(
            batch=import_batch,
            row_number=error["row_number"],
            column_name=error["column_name"],
            error_code=error["error_code"],
            error_message=error["error_message"],
            raw_data=error.get("raw_data", {}),
        )
        for error in errors
    ]

    ImportRowError.objects.bulk_create(
        records,
        batch_size=500,
    )

    return len(records)


def _flush_reference_chunk(
    import_file,
    sheet_name,
    reference_rows,
    import_batch=None,
):
    """
    Kiểm tra trùng và lưu một đợt mã tham chiếu.

    reference_rows có dạng:
    [
        {
            "key": "CN001",
            "row_number": 2,
            "raw_data": {...}
        }
    ]
    """

    if not reference_rows:
        return {
            "saved": 0,
            "errors": 0,
        }

    keys = [item["key"] for item in reference_rows]

    # Tìm các mã đã tồn tại từ những đợt trước.
    existing_keys = set(
        ImportReference.objects.filter(
            import_file=import_file,
            sheet_name=sheet_name,
            external_key__in=keys,
        ).values_list(
            "external_key",
            flat=True,
        )
    )

    seen_in_chunk = set()
    records = []
    errors = []

    for item in reference_rows:

        key = item["key"]

        # Mã trùng trong cùng một đợt hoặc đợt trước.
        if key in existing_keys or key in seen_in_chunk:

            errors.append({
                "row_number": item["row_number"],
                "column_name": "MaChuNuoiFile",
                "error_code": "DUPLICATE_REFERENCE",
                "error_message": (
                    f"Mã tham chiếu '{key}' bị trùng "
                    f"trong sheet {sheet_name}."
                ),
                "raw_data": item.get("raw_data", {}),
            })

            continue

        seen_in_chunk.add(key)

        records.append(
            ImportReference(
                import_file=import_file,
                sheet_name=sheet_name,
                external_key=key,
                source_row_number=item["row_number"],
            )
        )

    saved_count = 0

    if records:
        # Dùng transaction để tránh ghi dở một đợt.
        with transaction.atomic():

            ImportReference.objects.bulk_create(
                records,
                batch_size=500,
            )

        saved_count = len(records)

    if errors and import_batch is not None:
        _save_relation_errors(
            import_batch,
            errors,
        )

    return {
        "saved": saved_count,
        "errors": len(errors),
        "error_details": errors,
    }


def build_reference_index(
    import_file,
    rows,
    source_sheet,
    key_column,
    import_batch=None,
    chunk_size=DEFAULT_RELATION_BATCH_SIZE,
):
    """
    Tạo danh mục mã tham chiếu từ một sheet.

    Ví dụ:
    - source_sheet = CHU_NUOI
    - key_column = MaChuNuoiFile

    Hàm đọc tuần tự, không tải toàn bộ sheet vào RAM.

    Lưu ý:
    Chỉ gọi một lần cho mỗi sheet nguồn trong một lượt
    kiểm tra file. Hàm sẽ xóa danh mục tham chiếu cũ
    của sheet đó trước khi tạo lại.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0.")

    # Xóa dữ liệu tham chiếu cũ của đúng sheet.
    ImportReference.objects.filter(
        import_file=import_file,
        sheet_name=source_sheet,
    ).delete()

    total_rows = 0
    total_saved = 0
    total_errors = 0

    reference_buffer = []

    try:
        for row in rows:

            total_rows += 1

            row_number = row.get("_row_number", 0)
            value = row.get(key_column)
            key = _normalize_key(value)

            if not key:

                total_errors += 1

                if import_batch is not None:
                    _save_relation_errors(
                        import_batch,
                        [{
                            "row_number": row_number,
                            "column_name": key_column,
                            "error_code": "MISSING_REFERENCE",
                            "error_message": (
                                f"Cột {key_column} không được để trống."
                            ),
                            "raw_data": row,
                        }],
                    )

                continue

            if len(key) > MAX_REFERENCE_LENGTH:

                total_errors += 1

                if import_batch is not None:
                    _save_relation_errors(
                        import_batch,
                        [{
                            "row_number": row_number,
                            "column_name": key_column,
                            "error_code": "REFERENCE_TOO_LONG",
                            "error_message": (
                                f"Mã tham chiếu không được vượt quá "
                                f"{MAX_REFERENCE_LENGTH} ký tự."
                            ),
                            "raw_data": row,
                        }],
                    )

                continue

            reference_buffer.append({
                "key": key,
                "row_number": row_number,
                "raw_data": row,
            })

            if len(reference_buffer) >= chunk_size:

                result = _flush_reference_chunk(
                    import_file,
                    source_sheet,
                    reference_buffer,
                    import_batch,
                )

                total_saved += result["saved"]
                total_errors += result["errors"]

                reference_buffer = []

        # Xử lý phần còn lại.
        if reference_buffer:

            result = _flush_reference_chunk(
                import_file,
                source_sheet,
                reference_buffer,
                import_batch,
            )

            total_saved += result["saved"]
            total_errors += result["errors"]

        return {
            "sheet_name": source_sheet,
            "total_rows": total_rows,
            "saved_references": total_saved,
            "error_rows": total_errors,
        }

    except Exception as exc:
        raise ImportRelationError(
            f"Không thể tạo danh mục tham chiếu cho sheet "
            f"{source_sheet}."
        ) from exc


def validate_foreign_references(
    import_file,
    rows,
    target_sheet,
    key_column,
    referenced_sheet,
    import_batch,
    chunk_size=DEFAULT_RELATION_BATCH_SIZE,
):
    """
    Kiểm tra mã tham chiếu của sheet con.

    Ví dụ:
    - target_sheet = THU_CUNG
    - key_column = MaChuNuoiFile
    - referenced_sheet = CHU_NUOI

    Nếu mã chủ nuôi không tồn tại trong danh mục tham chiếu,
    hệ thống ghi nhận lỗi FOREIGN_REFERENCE_NOT_FOUND.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0.")

    total_rows = 0
    valid_rows = 0
    error_rows = 0

    row_buffer = []

    def process_chunk(chunk):

        nonlocal valid_rows, error_rows

        keys = {
            item["key"]
            for item in chunk
            if item["key"]
        }

        existing_keys = set(
            ImportReference.objects.filter(
                import_file=import_file,
                sheet_name=referenced_sheet,
                external_key__in=keys,
            ).values_list(
                "external_key",
                flat=True,
            )
        )

        errors = []

        for item in chunk:

            key = item["key"]

            if not key:

                errors.append({
                    "row_number": item["row_number"],
                    "column_name": key_column,
                    "error_code": "MISSING_REFERENCE",
                    "error_message": (
                        f"Cột {key_column} không được để trống."
                    ),
                    "raw_data": item["raw_data"],
                })

            elif key not in existing_keys:

                errors.append({
                    "row_number": item["row_number"],
                    "column_name": key_column,
                    "error_code": "FOREIGN_REFERENCE_NOT_FOUND",
                    "error_message": (
                        f"Mã '{key}' không tồn tại trong "
                        f"sheet {referenced_sheet}."
                    ),
                    "raw_data": item["raw_data"],
                })

        error_rows += len(errors)
        valid_rows += len(chunk) - len(errors)

        if errors:
            _save_relation_errors(
                import_batch,
                errors,
            )

    try:
        for row in rows:

            total_rows += 1

            key = _normalize_key(
                row.get(key_column)
            )

            row_buffer.append({
                "key": key,
                "row_number": row.get("_row_number", 0),
                "raw_data": row,
            })

            if len(row_buffer) >= chunk_size:

                process_chunk(row_buffer)
                row_buffer = []

        if row_buffer:
            process_chunk(row_buffer)

        return {
            "sheet_name": target_sheet,
            "referenced_sheet": referenced_sheet,
            "total_rows": total_rows,
            "valid_rows": valid_rows,
            "error_rows": error_rows,
        }

    except Exception as exc:
        raise ImportRelationError(
            f"Không thể kiểm tra quan hệ giữa "
            f"{target_sheet} và {referenced_sheet}."
        ) from exc
