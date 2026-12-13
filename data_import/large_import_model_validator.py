"""
Kiểm tra dữ liệu nhập theo định nghĩa thực tế của Django Model.

Chức năng:
- Kiểm tra trường bắt buộc.
- Chuyển đổi kiểu dữ liệu.
- Kiểm tra giới hạn độ dài.
- Kiểm tra choices và validators của model.
- Kiểm tra trường không được phép nhập.
- Giữ nguyên thông tin khóa tham chiếu.
- Không ghi dữ liệu vào database.
"""

from django.core.exceptions import ValidationError

from .large_import_mapping import get_import_schema


def _is_empty(value):
    """Kiểm tra giá trị trống."""

    return (
        value is None
        or (
            isinstance(value, str)
            and value.strip() == ""
        )
    )


def _normalize_empty_value(value, model_field):
    """
    Chuẩn hóa giá trị trống theo cấu hình null của model.
    """

    if not _is_empty(value):
        return value

    if model_field.null:
        return None

    return ""


def _serialize_validation_error(error):
    """Chuyển ValidationError thành danh sách lỗi dễ lưu."""

    if hasattr(error, "error_list"):
        error_list = error.error_list
    else:
        error_list = [error]

    results = []

    for item in error_list:
        message = item.message

        if item.params:
            try:
                message = message % item.params
            except (TypeError, ValueError):
                message = str(message)

        results.append({
            "error_code": item.code or "INVALID_VALUE",
            "error_message": str(message),
        })

    return results


def validate_mapped_row(mapped_result):
    """
    Kiểm tra dữ liệu đã được map_import_row() ánh xạ.

    Đầu vào:
        Kết quả của map_import_row()

    Đầu ra:
        {
            "entity": ...,
            "data": ...,
            "references": ...,
            "external_key": ...,
            "is_valid": ...,
            "errors": [...]
        }

    Không thực hiện truy vấn ghi database.
    """

    entity = mapped_result["entity"]
    schema = get_import_schema(entity)
    model = schema["model"]

    cleaned_data = {}
    errors = list(mapped_result.get("errors", []))

    source_data = mapped_result.get("data", {})

    for field_name, value in source_data.items():

        # Không cho phép nhập trường không có trong schema.
        if field_name not in schema["fields"]:
            errors.append({
                "column_name": field_name,
                "error_code": "FIELD_NOT_ALLOWED",
                "error_message": (
                    f"Trường '{field_name}' không được phép nhập."
                ),
            })
            continue

        try:
            model_field = model._meta.get_field(field_name)

        except Exception:
            errors.append({
                "column_name": field_name,
                "error_code": "MODEL_FIELD_NOT_FOUND",
                "error_message": (
                    f"Không tìm thấy trường '{field_name}' trong model."
                ),
            })
            continue

        # Chỉ cho phép ánh xạ trường dữ liệu thông thường.
        if (
            model_field.primary_key
            or model_field.is_relation
            or not model_field.editable
        ):
            errors.append({
                "column_name": field_name,
                "error_code": "PROTECTED_FIELD",
                "error_message": (
                    f"Không được phép nhập trực tiếp trường '{field_name}'."
                ),
            })
            continue

        field_config = schema["fields"][field_name]

        # Kiểm tra trường bắt buộc.
        if _is_empty(value) and field_config["required"]:
            errors.append({
                "column_name": field_name,
                "error_code": "REQUIRED_FIELD_MISSING",
                "error_message": (
                    f"Trường '{field_name}' không được để trống."
                ),
            })
            continue

        value = _normalize_empty_value(value, model_field)

        try:
            # Django tự chuyển kiểu và kiểm tra:
            # - Kiểu dữ liệu
            # - blank/null
            # - max_length
            # - choices
            # - validators
            cleaned_value = model_field.clean(value, None)

            cleaned_data[field_name] = cleaned_value

        except ValidationError as exc:

            for error in _serialize_validation_error(exc):
                errors.append({
                    "column_name": field_name,
                    "error_code": error["error_code"],
                    "error_message": error["error_message"],
                })

    return {
        "entity": entity,
        "data": cleaned_data,
        "references": mapped_result.get("references", {}),
        "external_key": mapped_result.get("external_key"),
        "is_valid": len(errors) == 0,
        "errors": errors,
    }


def validate_import_row(row, entity):
    """
    Hàm kết hợp:
    1. Ánh xạ dữ liệu.
    2. Kiểm tra theo Django Model.
    """

    from .large_import_mapping import map_import_row

    mapped_result = map_import_row(row, entity)

    return validate_mapped_row(mapped_result)