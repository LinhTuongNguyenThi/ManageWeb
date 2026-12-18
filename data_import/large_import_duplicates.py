
"""
Kiểm tra dữ liệu chủ nuôi bị trùng lặp.

Phạm vi:
- Trùng số điện thoại trong cùng file nhập.
- Trùng email trong cùng file nhập.
- Trùng giữa các chunk và batch khác nhau.
- Trùng với dữ liệu đã tồn tại trong PostgreSQL.

Dữ liệu được xử lý theo từng chunk để hạn chế RAM.

Lưu ý:
- Mỗi ImportFile chỉ chạy một lượt kiểm tra trùng lặp.
- Các batch phải được xử lý tuần tự.
- Khi chạy lại từ đầu, cần xóa dữ liệu kiểm tra cũ.
"""

from itertools import islice

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Lower

from pets.models import ChuNuoi

from .models import (
    ImportUniqueValue,
    ImportRowError,
)

from .large_import_model_validator import validate_import_row


DEFAULT_DUPLICATE_CHUNK_SIZE = 1000
DEFAULT_ERROR_BATCH_SIZE = 500


def _normalize_value(field_name, value):
    """Chuẩn hóa giá trị trước khi kiểm tra trùng."""

    if value is None:
        return ""

    value = str(value).strip()

    if not value:
        return ""

    if field_name == "email":
        return value.casefold()

    return value


def _safe_raw_data(row):
    """Chuyển dữ liệu nguồn về dạng JSON có thể lưu."""

    result = {}

    for key, value in row.items():

        if key.startswith("_"):
            continue

        if value is None or isinstance(value, (str, int, float, bool)):
            result[key] = value
        else:
            result[key] = str(value)

    return result


def _chunks(iterable, size):
    """Chia iterator thành từng nhóm nhỏ."""

    iterator = iter(iterable)

    while True:
        chunk = list(islice(iterator, size))

        if not chunk:
            break

        yield chunk


def _get_existing_owner_values(phone_values, email_values):
    """
    Lấy số điện thoại và email đã tồn tại trong PostgreSQL.

    Không loại trừ chủ nuôi đã lưu trữ.
    """

    existing_phones = set()
    existing_emails = set()

    if phone_values:
        existing_phones = set(
            ChuNuoi.objects.filter(
                so_dien_thoai__in=phone_values
            ).values_list(
                "so_dien_thoai",
                flat=True,
            )
        )

    if email_values:
        existing_emails = set(
            ChuNuoi.objects.annotate(
                normalized_email=Lower("email")
            ).filter(
                normalized_email__in=email_values
            ).exclude(
                email=""
            ).values_list(
                "normalized_email",
                flat=True,
            )
        )

    return existing_phones, existing_emails


def _save_duplicate_errors(import_batch, errors):
    """Lưu lỗi theo từng nhóm nhỏ."""

    if not errors:
        return 0

    saved_count = 0

    for chunk in _chunks(errors, DEFAULT_ERROR_BATCH_SIZE):

        objects = [
            ImportRowError(
                batch=import_batch,
                row_number=item["row_number"],
                column_name=item["column_name"],
                error_code=item["error_code"],
                error_message=item["error_message"],
                raw_data=item["raw_data"],
            )
            for item in chunk
        ]

        ImportRowError.objects.bulk_create(
            objects,
            batch_size=DEFAULT_ERROR_BATCH_SIZE,
        )

        saved_count += len(objects)

    return saved_count


def _process_owner_chunk(import_file, import_batch, rows):
    """Xử lý một nhóm dòng chủ nuôi."""

    prepared_rows = []
    errors = []

    phone_values = set()
    email_values = set()

    # 1. Ánh xạ và kiểm tra kiểu dữ liệu.
    for row in rows:

        row_number = row.get("_row_number", 0)

        result = validate_import_row(
            row,
            "chu_nuoi",
        )

        if not result["is_valid"]:

            raw_data = _safe_raw_data(row)

            for validation_error in result["errors"]:

                errors.append({
                    "row_number": row_number,
                    "column_name": validation_error.get(
                        "column_name",
                        "",
                    ),
                    "error_code": validation_error.get(
                        "error_code",
                        "INVALID_VALUE",
                    ),
                    "error_message": validation_error.get(
                        "error_message",
                        "Dữ liệu không hợp lệ.",
                    ),
                    "raw_data": raw_data,
                })

            continue

        data = result["data"]

        phone = _normalize_value(
            "so_dien_thoai",
            data.get("so_dien_thoai"),
        )

        email = _normalize_value(
            "email",
            data.get("email"),
        )

        if phone:
            phone_values.add(phone)

        if email:
            email_values.add(email)

        prepared_rows.append({
            "row_number": row_number,
            "phone": phone,
            "email": email,
            "raw_data": _safe_raw_data(row),
        })

    # 2. Nếu không có dòng hợp lệ, vẫn phải lưu lỗi.
    if not prepared_rows:

        saved_count = _save_duplicate_errors(
            import_batch,
            errors,
        )

        return {
            "processed_rows": len(rows),
            "duplicate_count": saved_count,
        }

    # 3. Kiểm tra dữ liệu đã tồn tại trong PostgreSQL.
    existing_phones, existing_emails = (
        _get_existing_owner_values(
            phone_values,
            email_values,
        )
    )

    # 4. Đọc các khóa đã được lưu từ những chunk/batch trước.
    existing_query = Q()

    if phone_values:
        existing_query |= Q(
            field_name="so_dien_thoai",
            normalized_value__in=phone_values,
        )

    if email_values:
        existing_query |= Q(
            field_name="email",
            normalized_value__in=email_values,
        )

    existing_import_values = {}

    if phone_values or email_values:

        stored_values = ImportUniqueValue.objects.filter(
            import_file=import_file,
            entity="chu_nuoi",
        ).filter(
            existing_query
        ).values_list(
            "field_name",
            "normalized_value",
            "source_row_number",
        )

        existing_import_values = {
            (field_name, normalized_value): source_row
            for field_name, normalized_value, source_row
            in stored_values
        }

    # 5. So sánh và xác định dòng trùng.
    seen_current_chunk = {}
    new_records = []

    for item in prepared_rows:

        row_number = item["row_number"]
        raw_data = item["raw_data"]

        fields_to_check = [
            (
                "so_dien_thoai",
                item["phone"],
                existing_phones,
                "DUPLICATE_PHONE_DATABASE",
                "DUPLICATE_PHONE_FILE",
                "Số điện thoại",
            ),
            (
                "email",
                item["email"],
                existing_emails,
                "DUPLICATE_EMAIL_DATABASE",
                "DUPLICATE_EMAIL_FILE",
                "Email",
            ),
        ]

        for (
            field_name,
            value,
            database_values,
            database_error_code,
            file_error_code,
            display_name,
        ) in fields_to_check:

            if not value:
                continue

            key = (field_name, value)

            # Đã xuất hiện ở chunk hoặc batch trước.
            if key in existing_import_values:

                first_row = existing_import_values[key]

                errors.append({
                    "row_number": row_number,
                    "column_name": field_name,
                    "error_code": file_error_code,
                    "error_message": (
                        f"{display_name} đã xuất hiện "
                        f"tại dòng {first_row}."
                    ),
                    "raw_data": raw_data,
                })

                continue

            # Đã xuất hiện trước đó trong chunk hiện tại.
            if key in seen_current_chunk:

                first_row = seen_current_chunk[key]

                errors.append({
                    "row_number": row_number,
                    "column_name": field_name,
                    "error_code": file_error_code,
                    "error_message": (
                        f"{display_name} đã xuất hiện "
                        f"tại dòng {first_row}."
                    ),
                    "raw_data": raw_data,
                })

                continue

            # Ghi nhận lần xuất hiện đầu tiên.
            seen_current_chunk[key] = row_number

            new_records.append(
                ImportUniqueValue(
                    import_file=import_file,
                    entity="chu_nuoi",
                    field_name=field_name,
                    normalized_value=value,
                    source_row_number=row_number,
                )
            )

            # Kiểm tra trùng với PostgreSQL.
            if value in database_values:

                errors.append({
                    "row_number": row_number,
                    "column_name": field_name,
                    "error_code": database_error_code,
                    "error_message": (
                        f"{display_name} đã tồn tại trong hệ thống."
                    ),
                    "raw_data": raw_data,
                })

    # 6. Lưu khóa kiểm tra theo nhóm.
    if new_records:

        ImportUniqueValue.objects.bulk_create(
            new_records,
            batch_size=500,
            ignore_conflicts=True,
        )

    # 7. Lưu lỗi.
    saved_count = _save_duplicate_errors(
        import_batch,
        errors,
    )

    return {
        "processed_rows": len(rows),
        "duplicate_count": saved_count,
    }


def check_owner_duplicates(
    import_file,
    import_batch,
    rows,
    chunk_size=DEFAULT_DUPLICATE_CHUNK_SIZE,
):
    """
    Kiểm tra trùng dữ liệu chủ nuôi xuyên nhiều batch.

    import_file:
        Đối tượng ImportFile.

    import_batch:
        Batch đang được kiểm tra.

    rows:
        Iterator dữ liệu từ large_import_reader.

    chunk_size:
        Số dòng xử lý trong một nhóm.
    """

    if chunk_size <= 0:
        raise ValueError(
            "chunk_size phải lớn hơn 0."
        )

    total_rows = 0
    total_duplicates = 0

    for chunk in _chunks(rows, chunk_size):

        result = _process_owner_chunk(
            import_file,
            import_batch,
            chunk,
        )

        total_rows += result["processed_rows"]
        total_duplicates += result["duplicate_count"]

    return {
        "processed_rows": total_rows,
        "duplicate_count": total_duplicates,
    }
