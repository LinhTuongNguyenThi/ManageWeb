
import csv
import io

from openpyxl import Workbook

from django.test import SimpleTestCase

from .large_import_reader import (
    ImportFileError,
    iter_csv_rows,
    iter_xlsx_rows,
    iter_file_rows,
    iter_batches,
)


class LargeImportReaderTests(SimpleTestCase):

    def test_read_csv_successfully(self):
        content = (
            "HoTen,SoDienThoai,Email\n"
            "Nguyen Van A,0900000001,a@example.com\n"
            "Nguyen Van B,0900000002,b@example.com\n"
        )

        file_obj = io.BytesIO(content.encode("utf-8-sig"))

        rows = list(iter_csv_rows(file_obj))

        self.assertEqual(len(rows), 2)

        self.assertEqual(
            rows[0]["HoTen"],
            "Nguyen Van A",
        )

        self.assertEqual(
            rows[1]["SoDienThoai"],
            "0900000002",
        )

        self.assertEqual(rows[0]["_row_number"], 2)
        self.assertEqual(rows[1]["_row_number"], 3)

    def test_read_xlsx_successfully(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "CHU_NUOI"

        sheet.append(["HoTen", "SoDienThoai"])
        sheet.append(["Nguyen Van A", "0900000001"])
        sheet.append(["Nguyen Van B", "0900000002"])

        file_obj = io.BytesIO()
        workbook.save(file_obj)
        workbook.close()

        file_obj.seek(0)

        rows = list(iter_xlsx_rows(file_obj))

        self.assertEqual(len(rows), 2)

        self.assertEqual(
            rows[0]["HoTen"],
            "Nguyen Van A",
        )

        self.assertEqual(
            rows[1]["SoDienThoai"],
            "0900000002",
        )

        self.assertEqual(
            rows[0]["_sheet_name"],
            "CHU_NUOI",
        )

    def test_skip_huong_dan_sheet(self):
        workbook = Workbook()

        guide = workbook.active
        guide.title = "HUONG_DAN"
        guide.append(["NoiDung"])
        guide.append(["Huong dan nhap du lieu"])

        data_sheet = workbook.create_sheet("THU_CUNG")
        data_sheet.append(["TenThuCung"])
        data_sheet.append(["Milo"])

        file_obj = io.BytesIO()
        workbook.save(file_obj)
        workbook.close()

        file_obj.seek(0)

        rows = list(iter_xlsx_rows(file_obj))

        self.assertEqual(len(rows), 1)
        self.assertEqual(
            rows[0]["_sheet_name"],
            "THU_CUNG",
        )
        self.assertEqual(
            rows[0]["TenThuCung"],
            "Milo",
        )

    def test_reject_duplicate_csv_headers(self):
        content = (
            "HoTen,HoTen\n"
            "Nguyen Van A,Nguyen Van B\n"
        )

        file_obj = io.BytesIO(content.encode("utf-8-sig"))

        with self.assertRaises(ImportFileError):
            list(iter_csv_rows(file_obj))

    def test_iter_batches(self):
        rows = [
            {"id": 1},
            {"id": 2},
            {"id": 3},
            {"id": 4},
            {"id": 5},
        ]

        batches = list(
            iter_batches(rows, batch_size=2)
        )

        self.assertEqual(len(batches), 3)
        self.assertEqual(len(batches[0]), 2)
        self.assertEqual(len(batches[1]), 2)
        self.assertEqual(len(batches[2]), 1)

    def test_iter_batches_reject_invalid_size(self):
        rows = [{"id": 1}]

        with self.assertRaises(ValueError):
            list(iter_batches(rows, batch_size=0))

    def test_iter_file_rows_csv(self):
        content = (
            "HoTen\n"
            "Nguyen Van A\n"
        )

        file_obj = io.BytesIO(content.encode("utf-8-sig"))

        rows = list(
            iter_file_rows(file_obj, "CSV")
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["HoTen"], "Nguyen Van A")
