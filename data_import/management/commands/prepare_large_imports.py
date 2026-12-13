
from django.core.management.base import BaseCommand, CommandError

from data_import.large_import_pipeline import (
    prepare_import_job,
    LargeImportPipelineError,
)


class Command(BaseCommand):
    help = "Chuẩn bị dữ liệu nhập lớn và chia thành các batch."

    def add_arguments(self, parser):
        parser.add_argument(
            "--job-id",
            type=int,
            required=True,
            help="ID của ImportJob cần chuẩn bị.",
        )

        parser.add_argument(
            "--batch-size",
            type=int,
            default=5000,
            help="Số dòng dữ liệu trong mỗi batch. Mặc định: 5000.",
        )

    def handle(self, *args, **options):
        job_id = options["job_id"]
        batch_size = options["batch_size"]

        if batch_size <= 0:
            raise CommandError("--batch-size phải lớn hơn 0.")

        self.stdout.write(
            self.style.NOTICE(
                f"Bắt đầu chuẩn bị ImportJob #{job_id}..."
            )
        )

        try:
            result = prepare_import_job(
                job_id=job_id,
                batch_size=batch_size,
            )

        except LargeImportPipelineError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Đã chuẩn bị dữ liệu thành công."
            )
        )

        self.stdout.write(f"ImportJob: #{result['job_id']}")
        self.stdout.write(f"Tổng số dòng: {result['total_rows']:,}")
        self.stdout.write(f"Tổng số batch: {result['total_batches']:,}")
        self.stdout.write(f"Trạng thái: {result['status']}")
