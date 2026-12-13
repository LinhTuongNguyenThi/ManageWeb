
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from .large_import_validator import (
    validate_row,
    iter_validation_results,
)


class LargeImportValidatorTests(SimpleTestCase):

    def setUp(self):
        self.owner_rules = {
            "HoTen": {
                "required": True,
                "type": "str",
                "max_length": 100,
            },
            "SoDienThoai": {
                "required": True,
                "type": "str",
                "max_length": 15,
            },
            "Email": {
                "required": False,
                "type": "str",
                "max_length": 254,
            },
        }

    def test_valid_owner_row(self):
        row = {
            "HoTen": "Nguyen Van A",
            "SoDienThoai": "0900000001",
            "Email": "a@example.com",
            "_row_number": 2,
        }

        result = validate_row(row, self.owner_rules)

        self.assertTrue(result["is_valid"])
        self.assertEqual(result["cleaned_data"]["HoTen"], "Nguyen Van A")
        self.assertEqual(result["row_number"], 2)
        self.assertEqual(result["errors"], [])

    def test_required_field_cannot_be_empty(self):
        row = {
            "HoTen": "",
            "SoDienThoai": "0900000001",
            "Email": "",
            "_row_number": 3,
        }

        result = validate_row(row, self.owner_rules)

        self.assertFalse(result["is_valid"])
        self.assertTrue(
            any(
                error["error_code"] == "REQUIRED"
                and error["column_name"] == "HoTen"
                for error in result["errors"]
            )
        )

    def test_reject_value_exceeding_max_length(self):
        row = {
            "HoTen": "A" * 101,
            "SoDienThoai": "0900000001",
            "Email": "",
            "_row_number": 4,
        }

        result = validate_row(row, self.owner_rules)

        self.assertFalse(result["is_valid"])
        self.assertTrue(
            any(
                error["error_code"] == "MAX_LENGTH"
                for error in result["errors"]
            )
        )

    def test_reject_invalid_integer(self):
        rules = {
            "SoLuong": {
                "required": True,
                "type": "int",
            }
        }

        row = {
            "SoLuong": "abc",
            "_row_number": 5,
        }

        result = validate_row(row, rules)

        self.assertFalse(result["is_valid"])
        self.assertEqual(
            result["errors"][0]["error_code"],
            "INVALID_TYPE",
        )

    def test_reject_decimal_below_minimum(self):
        rules = {
            "DonGia": {
                "required": True,
                "type": "decimal",
                "min_value": Decimal("0"),
            }
        }

        row = {
            "DonGia": "-100",
            "_row_number": 6,
        }

        result = validate_row(row, rules)

        self.assertFalse(result["is_valid"])
        self.assertEqual(
            result["errors"][0]["error_code"],
            "MIN_VALUE",
        )

    def test_reject_value_not_in_choices(self):
        rules = {
            "GioiTinh": {
                "required": True,
                "type": "str",
                "choices": ["Đực", "Cái"],
            }
        }

        row = {
            "GioiTinh": "Không xác định",
            "_row_number": 7,
        }

        result = validate_row(row, rules)

        self.assertFalse(result["is_valid"])
        self.assertEqual(
            result["errors"][0]["error_code"],
            "INVALID_CHOICE",
        )

    def test_convert_date(self):
        rules = {
            "NgaySinh": {
                "required": True,
                "type": "date",
            }
        }

        row = {
            "NgaySinh": "13/12/2026",
            "_row_number": 8,
        }

        result = validate_row(row, rules)

        self.assertTrue(result["is_valid"])
        self.assertEqual(
            result["cleaned_data"]["NgaySinh"],
            date(2026, 12, 13),
        )

    def test_convert_boolean(self):
        rules = {
            "TrangThai": {
                "required": True,
                "type": "bool",
            }
        }

        row = {
            "TrangThai": "Có",
            "_row_number": 9,
        }

        result = validate_row(row, rules)

        self.assertTrue(result["is_valid"])
        self.assertIs(
            result["cleaned_data"]["TrangThai"],
            True,
        )

    def test_iter_validation_results(self):
        rows = [
            {
                "HoTen": "Nguyen Van A",
                "SoDienThoai": "0900000001",
                "Email": "",
                "_row_number": 2,
            },
            {
                "HoTen": "",
                "SoDienThoai": "0900000002",
                "Email": "",
                "_row_number": 3,
            },
        ]

        results = list(
            iter_validation_results(
                rows,
                self.owner_rules,
            )
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["is_valid"])
        self.assertFalse(results[1]["is_valid"])
