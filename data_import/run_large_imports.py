
from django.core.management.base import BaseCommand, CommandError

from data_import.large_import_pipeline import (
    run_import_job,
    LargeImportPipelineError,
)


class Command(BaseCommand):
    help = "Thực thi nhập dữ liệu lớn theo ImportJob ID."

    def add_arguments(self, parser):
        parser.add_argument(
            "job_id",
            type=int,
            help="ID của ImportJob cần thực thi.",
        )

    def handle(self, *args, **options):
        job_id = options["job_id"]

        try:
            result = run_import_job(job_id)

        except LargeImportPipelineError as exc:
            raise CommandError(str(exc))

        self.stdout.write(
            self.style.SUCCESS(
                f"Đã xử lý ImportJob #{result['job_id']}\n"
                f"Trạng thái: {result['status']}\n"
                f"Tổng dòng: {result['total_rows']}\n"
                f"Đã xử lý: {result['processed_rows']}\n"
                f"Thành công: {result['success_rows']}\n"
                f"Lỗi: {result['error_rows']}"
            )
        )
