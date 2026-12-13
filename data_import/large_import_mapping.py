"""
Cấu hình ánh xạ dữ liệu nhập lớn cho VetClinic.

Nguyên tắc:
- Chỉ cho phép nhập vào các model được khai báo tại đây.
- Không cho phép file nhập ghi đè khóa chính tự tăng.
- Không cho phép file nhập tự thay đổi trạng thái lưu trữ.
- Quan hệ giữa các bảng được xử lý thông qua mã tham chiếu trong file.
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
        Họ tên       -> HOTEN
        HoTen        -> HOTEN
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

    Cho phép nhiều alias của cùng một trường có tên
    chuẩn hóa giống nhau.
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

            if existing_field is not None and existing_field != field_name:
                raise ValueError(
                    f"Alias cột '{alias}' bị trùng giữa "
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
# 7. ÁNH XẠ MỘT DÒNG DỮ LIỆU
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

    alias_map = build_column_alias_map(schema)
    relation_map = build_relation_alias_map(schema)

    normalized_row = {}

    for original_name, value in row.items():

        if str(original_name).startswith("_"):
            continue

        normalized = normalize_mapping_header(original_name)

        if normalized:
            normalized_row[normalized] = value

    mapped_data = {}
    mapped_references = {}
    errors = []

    # Ánh xạ các trường thông thường.
    for normalized_name, value in normalized_row.items():

        field_name = alias_map.get(normalized_name)

        if field_name is not None:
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
                    f"Thiếu mã tham chiếu cho {relation_name}"
                ),
            })

    # Mã định danh riêng trong file.
    external_key_column = schema.get("external_key_column")

    external_key = None

    if external_key_column:
        normalized_key = normalize_mapping_header(
            external_key_column
        )

        external_key = normalized_row.get(normalized_key)

        if external_key is not None:
            external_key = str(external_key).strip()

        if external_key == "":
            external_key = None

    return {
        "entity": entity,
        "data": mapped_data,
        "references": mapped_references,
        "external_key": external_key,
        "errors": errors,
    }


# ============================================================
# 8. KIỂM TRA HEADER CỦA FILE
# ============================================================

def validate_import_headers(headers, entity):
    """
    Kiểm tra các cột bắt buộc trước khi xử lý dữ liệu.
    """

    schema = get_import_schema(entity)

    alias_map = build_column_alias_map(schema)
    relation_map = build_relation_alias_map(schema)

    normalized_headers = {
        normalize_mapping_header(header)
        for header in headers
    }

    errors = []

    for field_name, field_config in schema["fields"].items():

        if not field_config["required"]:
            continue

        aliases = list(field_config["aliases"])
        aliases.append(field_name)

        found = any(
            normalize_mapping_header(alias) in normalized_headers
            for alias in aliases
        )

        if not found:
            errors.append(
                f"Thiếu cột bắt buộc: {field_name}"
            )

    for relation_name, relation_config in schema.get(
        "relations", {}
    ).items():

        if not relation_config["required"]:
            continue

        reference_column = relation_config["reference_column"]

        if normalize_mapping_header(
            reference_column
        ) not in normalized_headers:

            errors.append(
                f"Thiếu cột tham chiếu: {reference_column}"
            )

    external_key_column = schema.get("external_key_column")

    if external_key_column:
        if normalize_mapping_header(
            external_key_column
        ) not in normalized_headers:

            errors.append(
                f"Thiếu cột mã tham chiếu: {external_key_column}"
            )

    return {
        "is_valid": not errors,
        "errors": errors,
    }