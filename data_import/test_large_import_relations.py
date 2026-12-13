
from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import (
    ImportJob,
    ImportFile,
    ImportBatch,
    ImportReference,
    ImportRowError,
)

from .large_import_relations import (
    build_reference_index,
    validate_foreign_references,
)


class LargeImportRelationsTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="test_import_admin",
            password="test-password-123",
        )

        self.job = ImportJob.objects.create(
            name="Kiểm thử nhập dữ liệu lớn",
            created_by=self.user,
        )

        self.import_file = ImportFile.objects.create(
            job=self.job,
            file="data_import/test.csv",
            original_name="test.csv",
            file_format="CSV",
            file_size=100,
        )

        self.owner_batch = ImportBatch.objects.create(
            import_file=self.import_file,
            sheet_name="CHU_NUOI",
            batch_number=1,
            start_row=2,
            end_row=10,
            total_rows=9,
        )

        self.pet_batch = ImportBatch.objects.create(
            import_file=self.import_file,
            sheet_name="THU_CUNG",
            batch_number=1,
            start_row=2,
            end_row=10,
            total_rows=9,
        )

    def test_build_reference_index_successfully(self):
        rows = [
            {
                "MaChuNuoiFile": "CN001",
                "_row_number": 2,
            },
            {
                "MaChuNuoiFile": "CN002",
                "_row_number": 3,
            },
        ]

        result = build_reference_index(
            import_file=self.import_file,
            rows=iter(rows),
            source_sheet="CHU_NUOI",
            key_column="MaChuNuoiFile",
            import_batch=self.owner_batch,
            chunk_size=2,
        )

        self.assertEqual(result["total_rows"], 2)
        self.assertEqual(result["saved_references"], 2)
        self.assertEqual(result["error_rows"], 0)

        self.assertEqual(
            ImportReference.objects.filter(
                import_file=self.import_file,
                sheet_name="CHU_NUOI",
            ).count(),
            2,
        )

    def test_detect_duplicate_reference(self):
        rows = [
            {
                "MaChuNuoiFile": "CN001",
                "_row_number": 2,
            },
            {
                "MaChuNuoiFile": "CN002",
                "_row_number": 3,
            },
            {
                "MaChuNuoiFile": "CN001",
                "_row_number": 4,
            },
        ]

        result = build_reference_index(
            import_file=self.import_file,
            rows=iter(rows),
            source_sheet="CHU_NUOI",
            key_column="MaChuNuoiFile",
            import_batch=self.owner_batch,
            chunk_size=2,
        )

        self.assertEqual(result["saved_references"], 2)
        self.assertEqual(result["error_rows"], 1)

        self.assertTrue(
            ImportRowError.objects.filter(
                batch=self.owner_batch,
                error_code="DUPLICATE_REFERENCE",
                row_number=4,
            ).exists()
        )

    def test_detect_empty_reference(self):
        rows = [
            {
                "MaChuNuoiFile": "",
                "_row_number": 2,
            },
            {
                "MaChuNuoiFile": "CN001",
                "_row_number": 3,
            },
        ]

        result = build_reference_index(
            import_file=self.import_file,
            rows=iter(rows),
            source_sheet="CHU_NUOI",
            key_column="MaChuNuoiFile",
            import_batch=self.owner_batch,
            chunk_size=2,
        )

        self.assertEqual(result["saved_references"], 1)
        self.assertEqual(result["error_rows"], 1)

        self.assertTrue(
            ImportRowError.objects.filter(
                batch=self.owner_batch,
                error_code="MISSING_REFERENCE",
                row_number=2,
            ).exists()
        )

    def test_validate_foreign_references_successfully(self):
        ImportReference.objects.create(
            import_file=self.import_file,
            sheet_name="CHU_NUOI",
            external_key="CN001",
            source_row_number=2,
        )

        rows = [
            {
                "MaChuNuoiFile": "CN001",
                "_row_number": 2,
            },
        ]

        result = validate_foreign_references(
            import_file=self.import_file,
            rows=iter(rows),
            target_sheet="THU_CUNG",
            key_column="MaChuNuoiFile",
            referenced_sheet="CHU_NUOI",
            import_batch=self.pet_batch,
            chunk_size=2,
        )

        self.assertEqual(result["total_rows"], 1)
        self.assertEqual(result["valid_rows"], 1)
        self.assertEqual(result["error_rows"], 0)

    def test_detect_missing_foreign_reference(self):
        ImportReference.objects.create(
            import_file=self.import_file,
            sheet_name="CHU_NUOI",
            external_key="CN001",
            source_row_number=2,
        )

        rows = [
            {
                "MaChuNuoiFile": "CN999",
                "_row_number": 2,
            },
        ]

        result = validate_foreign_references(
            import_file=self.import_file,
            rows=iter(rows),
            target_sheet="THU_CUNG",
            key_column="MaChuNuoiFile",
            referenced_sheet="CHU_NUOI",
            import_batch=self.pet_batch,
            chunk_size=2,
        )

        self.assertEqual(result["valid_rows"], 0)
        self.assertEqual(result["error_rows"], 1)

        self.assertTrue(
            ImportRowError.objects.filter(
                batch=self.pet_batch,
                error_code="FOREIGN_REFERENCE_NOT_FOUND",
                row_number=2,
            ).exists()
        )

    def test_detect_empty_foreign_reference(self):
        rows = [
            {
                "MaChuNuoiFile": "",
                "_row_number": 2,
            },
        ]

        result = validate_foreign_references(
            import_file=self.import_file,
            rows=iter(rows),
            target_sheet="THU_CUNG",
            key_column="MaChuNuoiFile",
            referenced_sheet="CHU_NUOI",
            import_batch=self.pet_batch,
            chunk_size=2,
        )

        self.assertEqual(result["valid_rows"], 0)
        self.assertEqual(result["error_rows"], 1)

        self.assertTrue(
            ImportRowError.objects.filter(
                batch=self.pet_batch,
                error_code="MISSING_REFERENCE",
                row_number=2,
            ).exists()
        )

    def test_reference_index_is_rebuilt(self):
        ImportReference.objects.create(
            import_file=self.import_file,
            sheet_name="CHU_NUOI",
            external_key="OLD001",
            source_row_number=2,
        )

        rows = [
            {
                "MaChuNuoiFile": "NEW001",
                "_row_number": 2,
            },
        ]

        build_reference_index(
            import_file=self.import_file,
            rows=iter(rows),
            source_sheet="CHU_NUOI",
            key_column="MaChuNuoiFile",
            import_batch=self.owner_batch,
            chunk_size=2,
        )

        self.assertFalse(
            ImportReference.objects.filter(
                import_file=self.import_file,
                sheet_name="CHU_NUOI",
                external_key="OLD001",
            ).exists()
        )

        self.assertTrue(
            ImportReference.objects.filter(
                import_file=self.import_file,
                sheet_name="CHU_NUOI",
                external_key="NEW001",
            ).exists()
        )
