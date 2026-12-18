
"""
Cấu hình ánh xạ dữ liệu nhập lớn cho VetClinic.

Nguyên tắc:
- Chỉ cho phép nhập vào các model được khai báo tại đây.
- Không cho phép file nhập ghi đè khóa chính tự tăng.
- Không cho phép file nhập tự thay đổi trạng thái lưu trữ.
- Quan hệ giữa các bảng được xử lý thông qua mã tham chiếu trong file.
- Phát hiện cột trùng và dữ liệu thiếu trước khi ghi database.
"""

import re
import unicodedata

from pets.models import ChuNuoi, ThuCung


# ============================================================
# 1. CÁC HÀM CHUẨN HÓA TÊN CỘT
# ============================================================

def normalize_mapping_header(value):
    """
    Chuẩn hóa tên cột để đối chiếu các cách viết khác nhau.

    Ví dụ:
        Họ tên        -> HOTEN
        HoTen         -> HOTEN
        Số điện thoại -> SODIENTHOAI
    """
    if value is None:
        return ""

    text = str(value).strip().upper()
    text = text.replace("Đ", "D")

    text = unicodedata.normalize("NFD", text)

    text = "".join(
        char
        for char in text
        if unicodedata.category(char) != "Mn"
    )

    return re.sub(r"[^A-Z0-9]", "", text)


# ============================================================
# 2. CẤU HÌNH BẢNG CHỦ NUÔI
# ============================================================

OWNER_IMPORT_SCHEMA = {
    "entity": "chu_nuoi",

    "model": ChuNuoi,

    "table": "CHU_NUOI",

    "sheet_aliases": [
        "CHU_NUOI",
        "CHUNUOI",
        "OWNERS",
    ],

    # Mã tham chiếu riêng trong file.
    # Không phải khóa chính MaChuNuoi của PostgreSQL.
    "external_key_column": "MaChuNuoiFile",

    "fields": {
        "ho_ten": {
            "aliases": [
                "HoTen",
                "Họ tên",
                "Tên chủ nuôi",
            ],
            "required": True,
        },

        "so_dien_thoai": {
            "aliases": [
                "SoDienThoai",
                "Số điện thoại",
                "SDT",
                "Điện thoại",
            ],
            "required": True,
        },

        "email": {
            "aliases": [
                "Email",
                "E-mail",
            ],
            "required": False,
        },

        "dia_chi": {
            "aliases": [
                "DiaChi",
                "Địa chỉ",
            ],
            "required": True,
        },
    },

    # Những trường không được phép nhập trực tiếp.
    "protected_fields": [
        "ma_chu_nuoi",
        "profile",
        "is_archived",
        "archived_at",
    ],
}


# ============================================================
# 3. CẤU HÌNH BẢNG THÚ CƯNG
# ============================================================

PET_IMPORT_SCHEMA = {
    "entity": "thu_cung",

    "model": ThuCung,

    "table": "THU_CUNG",

    "sheet_aliases": [
        "THU_CUNG",
        "THUCUNG",
        "PETS",
    ],

    # Mã tham chiếu riêng của thú cưng trong file.
    "external_key_column": "MaThuCungFile",

    "fields": {
        "ten_thu_cung": {
            "aliases": [
                "TenThuCung",
                "Tên thú cưng",
                "Tên thú nuôi",
            ],
            "required": True,
        },

        "loai": {
            "aliases": [
                "Loai",
                "Loài",
            ],
            "required": True,
        },

        "giong": {
            "aliases": [
                "Giong",
                "Giống",
            ],
            "required": False,
        },

        "ngay_sinh": {
            "aliases": [
                "NgaySinh",
                "Ngày sinh",
                "DOB",
            ],
            "required": False,
        },

        "gioi_tinh": {
            "aliases": [
                "GioiTinh",
                "Giới tính",
            ],
            "required": True,
        },
    },

    # Thông tin liên kết với chủ nuôi.
    "relations": {
        "chu_nuoi": {
            "model_field": "chu_nuoi",

            "reference_column": "MaChuNuoiFile",

            "referenced_entity": "chu_nuoi",

            "required": True,
        },
    },

    "protected_fields": [
        "ma_thu_cung",
        "is_archived",
        "archived_at",
    ],
}


# ============================================================
# 4. DANH SÁCH MODEL ĐƯỢC PHÉP NHẬP
# ============================================================

IMPORT_SCHEMAS = {
    "chu_nuoi": OWNER_IMPORT_SCHEMA,
    "thu_cung": PET_IMPORT_SCHEMA,
}


# ============================================================
# 5. TẠO DANH SÁCH ALIAS ĐỂ TRA CỨU
# ============================================================

def build_column_alias_map(schema):
    """
    Tạo ánh xạ:

        Tên cột trong file -> tên trường Django model.

    Không cho phép một alias thuộc hai trường khác nhau.
    """
    alias_map = {}

    for field_name, field_config in schema["fields"].items():
        aliases = list(field_config["aliases"])
        aliases.append(field_name)

        for alias in aliases:
            normalized = normalize_mapping_header(alias)

            if not normalized:
                continue

            existing_field = alias_map.get(normalized)

            if (
                existing_field is not None
                and existing_field != field_name
            ):
                raise ValueError(
                    f"Alias '{alias}' bị trùng giữa "
                    f"'{existing_field}' và '{field_name}'."
                )

            alias_map[normalized] = field_name

    return alias_map


def build_relation_alias_map(schema):
    """
    Tạo ánh xạ tên cột tham chiếu.
    """
    relation_map = {}

    for relation_name, relation_config in schema.get(
        "relations", {}
    ).items():

        column_name = relation_config["reference_column"]
        normalized = normalize_mapping_header(column_name)

        if not normalized:
            raise ValueError(
                f"Tên cột tham chiếu không hợp lệ: {column_name}"
            )

        existing_relation = relation_map.get(normalized)

        if (
            existing_relation is not None
            and existing_relation != relation_name
        ):
            raise ValueError(
                f"Cột tham chiếu '{column_name}' bị trùng."
            )

        relation_map[normalized] = relation_name

    return relation_map


# ============================================================
# 6. TRA CỨU CẤU HÌNH
# ============================================================

def get_import_schema(entity):
    """
    Lấy cấu hình theo tên thực thể.
    """
    schema = IMPORT_SCHEMAS.get(entity)

    if schema is None:
        raise ValueError(
            f"Không hỗ trợ loại dữ liệu nhập: {entity}"
        )

    return schema


def get_schema_by_sheet(sheet_name):
    """
    Tìm cấu hình dựa trên tên sheet Excel.
    """
    normalized_sheet = normalize_mapping_header(sheet_name)

    for schema in IMPORT_SCHEMAS.values():
        for alias in schema["sheet_aliases"]:

            if normalize_mapping_header(alias) == normalized_sheet:
                return schema

    return None


# ============================================================
# 7. KIỂM TRA CẤU HÌNH ÁNH XẠ
# ============================================================

def validate_schema_configuration(schema):
    """
    Kiểm tra tính hợp lệ của cấu hình schema.

    Đảm bảo:
    - Model được khai báo rõ ràng.
    - Không ánh xạ vào trường được bảo vệ.
    - Tên trường tồn tại trong model.
    - Tên trường quan hệ tồn tại trong model.
    - Các alias không bị xung đột.
    """
    model = schema.get("model")

    if model is None:
        raise ValueError(
            f"Schema '{schema.get('entity')}' chưa khai báo model."
        )

    protected_fields = set(
        schema.get("protected_fields", [])
    )

    for field_name in schema["fields"]:
        if field_name in protected_fields:
            raise ValueError(
                f"Không được nhập trường được bảo vệ: {field_name}"
            )

        try:
            model._meta.get_field(field_name)
        except Exception as exc:
            raise ValueError(
                f"Trường '{field_name}' không tồn tại trong "
                f"model '{model.__name__}'."
            ) from exc

    for relation_name, relation_config in schema.get(
        "relations", {}
    ).items():

        model_field = relation_config["model_field"]

        if model_field in protected_fields:
            raise ValueError(
                f"Quan hệ '{model_field}' nằm trong danh sách "
                "trường được bảo vệ."
            )

        try:
            model._meta.get_field(model_field)
        except Exception as exc:
            raise ValueError(
                f"Quan hệ '{model_field}' không tồn tại trong "
                f"model '{model.__name__}'."
            ) from exc

    build_column_alias_map(schema)
    build_relation_alias_map(schema)

    return True


# ============================================================
# 8. ÁNH XẠ MỘT DÒNG DỮ LIỆU
# ============================================================

def map_import_row(row, entity):
    """
    Chuyển một dòng dữ liệu đầu vào thành dữ liệu phù hợp
    với model Django.

    Không ghi dữ liệu vào database tại hàm này.

    Kết quả:
        {
            "entity": "chu_nuoi",
            "data": {...},
            "references": {...},
            "external_key": "...",
            "errors": [...]
        }
    """
    schema = get_import_schema(entity)

    validate_schema_configuration(schema)

    alias_map = build_column_alias_map(schema)
    relation_map = build_relation_alias_map(schema)

    normalized_row = {}
    errors = []

    # Chuẩn hóa các cột đầu vào.
    for original_name, value in row.items():

        if str(original_name).startswith("_"):
            continue

        normalized = normalize_mapping_header(original_name)

        if not normalized:
            continue

        if normalized in normalized_row:
            errors.append({
                "column_name": str(original_name),
                "error_code": "DUPLICATE_COLUMN",
                "error_message": (
                    f"Cột '{original_name}' bị trùng sau "
                    "khi chuẩn hóa tên."
                ),
            })
            continue

        normalized_row[normalized] = value

    mapped_data = {}
    mapped_references = {}

    # Ánh xạ trường thông thường.
    mapped_fields = {}

    for normalized_name, value in normalized_row.items():

        field_name = alias_map.get(normalized_name)

        if field_name is not None:
            if field_name in mapped_fields:
                errors.append({
                    "column_name": normalized_name,
                    "error_code": "DUPLICATE_FIELD_MAPPING",
                    "error_message": (
                        f"Nhiều cột cùng ánh xạ đến trường "
                        f"'{field_name}'."
                    ),
                })
                continue

            mapped_fields[field_name] = normalized_name
            mapped_data[field_name] = value

    # Ánh xạ các khóa tham chiếu.
    for normalized_name, value in normalized_row.items():

        relation_name = relation_map.get(normalized_name)

        if relation_name is not None:
            mapped_references[relation_name] = value

    # Kiểm tra trường bắt buộc.
    for field_name, field_config in schema["fields"].items():

        value = mapped_data.get(field_name)

        if field_config["required"] and (
            value is None or str(value).strip() == ""
        ):
            errors.append({
                "column_name": field_name,
                "error_code": "REQUIRED_FIELD_MISSING",
                "error_message": (
                    f"Thiếu dữ liệu bắt buộc: {field_name}"
                ),
            })

    # Kiểm tra quan hệ bắt buộc.
    for relation_name, relation_config in schema.get(
        "relations", {}
    ).items():

        value = mapped_references.get(relation_name)

        if relation_config["required"] and (
            value is None or str(value).strip() == ""
        ):
            errors.append({
                "column_name": relation_config["reference_column"],
                "error_code": "REFERENCE_MISSING",
                "error_message": (
                    f"Thiếu mã tham chiếu cho {relation_name}."
                ),
            })

    # Lấy mã định danh riêng trong file.
    external_key_column = schema.get("external_key_column")
    external_key = None

    if external_key_column:
        normalized_key = normalize_mapping_header(
            external_key_column
        )

        external_key = normalized_row.get(normalized_key)

        if external_key is not None:
            external_key = str(external_key).strip() or None

        if external_key is None:
            errors.append({
                "column_name": external_key_column,
                "error_code": "EXTERNAL_KEY_MISSING",
                "error_message": (
                    f"Thiếu mã tham chiếu: {external_key_column}."
                ),
            })

    return {
        "entity": entity,
        "data": mapped_data,
        "references": mapped_references,
        "external_key": external_key,
        "errors": errors,
    }


# ============================================================
# 9. KIỂM TRA HEADER CỦA FILE
# ============================================================

def validate_import_headers(headers, entity):
    """
    Kiểm tra cấu trúc header trước khi nhập dữ liệu.

    Kiểm tra:
    - Các trường bắt buộc.
    - Các cột tham chiếu bắt buộc.
    - Mã định danh riêng trong file.
    - Cột bị trùng sau chuẩn hóa.
    - Nhiều cột cùng ánh xạ đến một trường.
    """
    schema = get_import_schema(entity)

    validate_schema_configuration(schema)

    alias_map = build_column_alias_map(schema)
    relation_map = build_relation_alias_map(schema)

    errors = []
    normalized_headers = []
    seen_headers = set()

    # Chuẩn hóa và kiểm tra cột trùng.
    for header in headers:

        normalized = normalize_mapping_header(header)

        if not normalized:
            errors.append(
                f"Tên cột không hợp lệ: '{header}'."
            )
            continue

        if normalized in seen_headers:
            errors.append(
                f"Cột '{header}' bị trùng sau khi chuẩn hóa."
            )
            continue

        seen_headers.add(normalized)
        normalized_headers.append(normalized)

    normalized_header_set = set(normalized_headers)

    # Kiểm tra các trường bắt buộc.
    for field_name, field_config in schema["fields"].items():

        if not field_config["required"]:
            continue

        aliases = list(field_config["aliases"])
        aliases.append(field_name)

        found = any(
            normalize_mapping_header(alias)
            in normalized_header_set
            for alias in aliases
        )

        if not found:
            errors.append(
                f"Thiếu cột bắt buộc: {field_name}."
            )

    # Kiểm tra cột quan hệ.
    for relation_name, relation_config in schema.get(
        "relations", {}
    ).items():

        if not relation_config["required"]:
            continue

        reference_column = relation_config["reference_column"]

        if normalize_mapping_header(
            reference_column
        ) not in normalized_header_set:

            errors.append(
                f"Thiếu cột tham chiếu: {reference_column}."
            )

    # Kiểm tra mã định danh riêng.
    external_key_column = schema.get("external_key_column")

    if external_key_column:
        if normalize_mapping_header(
            external_key_column
        ) not in normalized_header_set:

            errors.append(
                f"Thiếu cột mã tham chiếu: {external_key_column}."
            )

    # Kiểm tra nhiều cột cùng ánh xạ đến một trường.
    mapped_fields = {}

    for header in normalized_headers:

        field_name = alias_map.get(header)

        if field_name is not None:
            if field_name in mapped_fields:
                errors.append(
                    f"Nhiều cột cùng ánh xạ đến trường "
                    f"'{field_name}'."
                )
            else:
                mapped_fields[field_name] = header

    # Không cho phép một cột vừa là trường thông thường
    # vừa là cột quan hệ.
    for header in normalized_headers:

        if (
            header in alias_map
            and header in relation_map
        ):
            errors.append(
                f"Cột '{header}' vừa ánh xạ trường dữ liệu "
                "vừa ánh xạ quan hệ."
            )

    return {
        "is_valid": not errors,
        "errors": errors,
    }


# ============================================================
# 10. KIỂM TRA TOÀN BỘ CẤU HÌNH IMPORT
# ============================================================

def validate_all_import_schemas():
    """
    Kiểm tra tất cả schema được phép nhập.
    Dùng khi chạy kiểm tra hệ thống hoặc kiểm thử.
    """
    for schema in IMPORT_SCHEMAS.values():
        validate_schema_configuration(schema)

    return True
