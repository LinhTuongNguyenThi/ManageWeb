from django.contrib.auth import get_user_model
from django.test import TestCase

from pets.models import ChuNuoi

from .models import (
    ImportJob,
    ImportFile,
    ImportBatch,
    ImportRowError,
    ImportUniqueValue,
)
from .large_import_duplicates import check_owner_duplicates


class OwnerDuplicateImportTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="duplicate_test_user",
            password="test-password",
        )

        self.job = ImportJob.objects.create(
            name="Kiểm thử trùng chủ nuôi",
            created_by=self.user,
        )

        self.import_file = ImportFile.objects.create(
            job=self.job,
            file="test_duplicates.csv",
            original_name="test_duplicates.csv",
            file_format="CSV",
            file_size=0,
            sha256="a" * 64,
            status="READY",
        )

    def create_batch(self, number):
        return ImportBatch.objects.create(
            import_file=self.import_file,
            sheet_name="CHU_NUOI",
            batch_number=number,
            start_row=2,
            end_row=3,
            total_rows=2,
        )

    def make_owner_row(
        self,
        row_number,
        phone,
        email,
    ):
        return {
            "_row_number": row_number,
            "_sheet_name": "CHU_NUOI",
            "MaChuNuoiFile": f"CN{row_number}",
            "Họ tên": f"Nguyễn Văn {row_number}",
            "Số điện thoại": phone,
            "Email": email,
            "Địa chỉ": "Hà Nội",
        }

    def test_duplicate_inside_same_batch(self):
        batch = self.create_batch(1)

        rows = [
            self.make_owner_row(
                2,
                "0901111111",
                "owner@example.com",
            ),
            self.make_owner_row(
                3,
                "0901111111",
                "OWNER@example.com",
            ),
        ]

        result = check_owner_duplicates(
            self.import_file,
            batch,
            iter(rows),
        )

        self.assertEqual(result["processed_rows"], 2)
        self.assertEqual(result["duplicate_count"], 2)

        self.assertEqual(
            ImportRowError.objects.filter(batch=batch).count(),
            2,
        )

    def test_duplicate_across_two_batches(self):
        batch1 = self.create_batch(1)
        batch2 = self.create_batch(2)

        first_result = check_owner_duplicates(
            self.import_file,
            batch1,
            iter([
                self.make_owner_row(
                    2,
                    "0902222222",
                    "cross@example.com",
                )
            ]),
        )

        second_result = check_owner_duplicates(
            self.import_file,
            batch2,
            iter([
                self.make_owner_row(
                    3,
                    "0902222222",
                    "CROSS@example.com",
                )
            ]),
        )

        self.assertEqual(first_result["duplicate_count"], 0)
        self.assertEqual(second_result["duplicate_count"], 2)

    def test_duplicate_with_existing_database_owner(self):
        batch = self.create_batch(1)

        ChuNuoi.objects.create(
            ho_ten="Chủ nuôi đã tồn tại",
            so_dien_thoai="0903333333",
            email="existing@example.com",
            dia_chi="Hà Nội",
        )

        result = check_owner_duplicates(
            self.import_file,
            batch,
            iter([
                self.make_owner_row(
                    2,
                    "0903333333",
                    "EXISTING@example.com",
                )
            ]),
        )

        self.assertEqual(result["duplicate_count"], 2)

        error_codes = set(
            ImportRowError.objects.filter(
                batch=batch
            ).values_list(
                "error_code",
                flat=True,
            )
        )

        self.assertEqual(
            error_codes,
            {
                "DUPLICATE_PHONE_DATABASE",
                "DUPLICATE_EMAIL_DATABASE",
            },
        )

    def test_unique_values_are_saved(self):
        batch = self.create_batch(1)

        check_owner_duplicates(
            self.import_file,
            batch,
            iter([
                self.make_owner_row(
                    2,
                    "0904444444",
                    "unique@example.com",
                )
            ]),
        )

        self.assertEqual(
            ImportUniqueValue.objects.filter(
                import_file=self.import_file,
                entity="chu_nuoi",
            ).count(),
            2,
        )

    def test_invalid_model_data_is_saved_as_error(self):
        batch = self.create_batch(1)

        result = check_owner_duplicates(
            self.import_file,
            batch,
            iter([
                {
                    "_row_number": 2,
                    "_sheet_name": "CHU_NUOI",
                    "MaChuNuoiFile": "CN005",
                    "Họ tên": "A" * 150,
                    "Địa chỉ": "Hà Nội",
                }
            ]),
        )

        errors = list(
            ImportRowError.objects.filter(
                batch=batch
            ).values_list(
                "column_name",
                "error_code",
            )
        )

        self.assertEqual(result["processed_rows"], 1)
        self.assertEqual(len(errors), 2)

        error_codes = {item[1] for item in errors}

        self.assertIn("REQUIRED_FIELD_MISSING", error_codes)
        self.assertIn("max_length", error_codes)