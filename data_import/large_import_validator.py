
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .models import ImportRowError


DEFAULT_ERROR_BATCH_SIZE = 500


class ImportValidationError(Exception):
    """Lỗi cấu hình hoặc xử lý kiểm tra dữ liệu."""


def _is_empty(value):
    return value is None or (
        isinstance(value, str) and value.strip() == ""
    )


def _json_safe(value):
    """
    Chuyển dữ liệu về dạng có thể lưu trong JSONField.
    """
    if isinstance(value, (date, datetime)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, dict):
        return {
            str(key): _json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)


def _convert_value(value, data_type):
    """
    Chuyển dữ liệu đầu vào về kiểu dữ liệu mong muốn.
    """

    if data_type == "str":
        return str(value).strip()

    if data_type == "int":
        if isinstance(value, bool):
            raise ValueError

        converted = int(value)

        # Không chấp nhận số thập phân bị cắt mất phần lẻ.
        if isinstance(value, float) and not value.is_integer():
            raise ValueError

        return converted

    if data_type == "decimal":
        converted = Decimal(str(value).strip())

        if not converted.is_finite():
            raise ValueError

        return converted

    if data_type == "date":
        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        value = str(value).strip()

        for date_format in (
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d-%m-%Y",
        ):
            try:
                return datetime.strptime(
                    value,
                    date_format,
                ).date()
            except ValueError:
                continue

        raise ValueError

    if data_type == "datetime":
        if isinstance(value, datetime):
            return value

        value = str(value).strip()

        for date_format in (
            "%Y-%m-%d %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
        ):
            try:
                return datetime.strptime(
                    value,
                    date_format,
                )
            except ValueError:
                continue

        raise ValueError

    if data_type == "bool":
        if isinstance(value, bool):
            return value

        normalized = str(value).strip().lower()

        true_values = {"true", "1", "yes", "co", "có"}
        false_values = {"false", "0", "no", "khong", "không"}

        if normalized in true_values:
            return True

        if normalized in false_values:
            return False

        raise ValueError

    raise ImportValidationError(
        f"Kiểu dữ liệu không được hỗ trợ: {data_type}"
    )


def validate_row(row, field_rules):
    """
    Kiểm tra một dòng dữ liệu.

    field_rules có dạng:

    {
        "HoTen": {
            "required": True,
            "type": "str",
            "max_length": 100
        }
    }

    Trả về:
    {
        "is_valid": bool,
        "cleaned_data": dict,
        "errors": list
    }
    """

    cleaned_data = {}
    errors = []

    row_number = row.get("_row_number", 0)

    for column_name, rule in field_rules.items():

        value = row.get(column_name)

        required = rule.get("required", False)
        data_type = rule.get("type", "str")
        max_length = rule.get("max_length")
        min_value = rule.get("min_value")
        max_value = rule.get("max_value")
        choices = rule.get("choices")

        # Kiểm tra trường bắt buộc.
        if _is_empty(value):

            if required:
                errors.append({
                    "row_number": row_number,
                    "column_name": column_name,
                    "error_code": "REQUIRED",
                    "error_message": (
                        f"Cột {column_name} không được để trống."
                    ),
                })

            cleaned_data[column_name] = None
            continue

        # Chuyển kiểu dữ liệu.
        try:
            converted_value = _convert_value(
                value,
                data_type,
            )

        except (ValueError, TypeError, InvalidOperation):
            errors.append({
                "row_number": row_number,
                "column_name": column_name,
                "error_code": "INVALID_TYPE",
                "error_message": (
                    f"Cột {column_name} không đúng kiểu "
                    f"dữ liệu {data_type}."
                ),
            })
            continue

        # Kiểm tra độ dài văn bản.
        if (
            max_length is not None
            and isinstance(converted_value, str)
            and len(converted_value) > max_length
        ):
            errors.append({
                "row_number": row_number,
                "column_name": column_name,
                "error_code": "MAX_LENGTH",
                "error_message": (
                    f"Cột {column_name} vượt quá "
                    f"{max_length} ký tự."
                ),
            })
            continue

        # Kiểm tra giá trị nhỏ nhất.
        if min_value is not None and converted_value < min_value:
            errors.append({
                "row_number": row_number,
                "column_name": column_name,
                "error_code": "MIN_VALUE",
                "error_message": (
                    f"Cột {column_name} phải lớn hơn "
                    f"hoặc bằng {min_value}."
                ),
            })
            continue

        # Kiểm tra giá trị lớn nhất.
        if max_value is not None and converted_value > max_value:
            errors.append({
                "row_number": row_number,
                "column_name": column_name,
                "error_code": "MAX_VALUE",
                "error_message": (
                    f"Cột {column_name} không được lớn hơn "
                    f"{max_value}."
                ),
            })
            continue

        # Kiểm tra tập giá trị cho phép.
        if choices is not None and converted_value not in choices:
            errors.append({
                "row_number": row_number,
                "column_name": column_name,
                "error_code": "INVALID_CHOICE",
                "error_message": (
                    f"Cột {column_name} có giá trị "
                    f"không hợp lệ."
                ),
            })
            continue

        cleaned_data[column_name] = converted_value

    return {
        "is_valid": len(errors) == 0,
        "cleaned_data": cleaned_data,
        "errors": errors,
        "row_number": row_number,
    }


def iter_validation_results(rows, field_rules):
    """
    Kiểm tra tuần tự các dòng dữ liệu.

    Dùng yield để không phải giữ toàn bộ kết quả trong RAM.
    """

    for row in rows:
        yield validate_row(row, field_rules)


def save_validation_errors(
    import_batch,
    errors,
    chunk_size=DEFAULT_ERROR_BATCH_SIZE,
):
    """
    Lưu lỗi vào DATA_IMPORT_ROW_ERROR theo từng đợt nhỏ.

    errors là iterable, không bắt buộc phải là list.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0.")

    error_buffer = []
    total_saved = 0

    for error in errors:

        error_buffer.append(
            ImportRowError(
                batch=import_batch,
                row_number=error["row_number"],
                column_name=error["column_name"],
                error_code=error["error_code"],
                error_message=error["error_message"],
                raw_data=_json_safe(
                    error.get("raw_data", {})
                ),
            )
        )

        if len(error_buffer) >= chunk_size:

            ImportRowError.objects.bulk_create(
                error_buffer,
                batch_size=chunk_size,
            )

            total_saved += len(error_buffer)
            error_buffer = []

    # Ghi phần lỗi còn lại.
    if error_buffer:

        ImportRowError.objects.bulk_create(
            error_buffer,
            batch_size=chunk_size,
        )

        total_saved += len(error_buffer)

    return total_saved
