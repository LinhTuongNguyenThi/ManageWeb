
from django.core.management.base import BaseCommand, CommandError

from data_import.large_import_recovery import (
    find_stale_jobs,
    recover_import_job,
    ImportRecoveryError,
)


class Command(BaseCommand):
    help = "Kiểm tra và khôi phục công việc nhập dữ liệu bị gián đoạn."

    def add_arguments(self, parser):
        parser.add_argument(
            "--timeout",
            type=int,
            default=30,
            help="Số phút trước khi coi công việc là bị gián đoạn.",
        )

        parser.add_argument(
            "--recover",
            type=int,
            help="ID công việc cần đánh dấu FAILED sau khi kiểm tra.",
        )

    def handle(self, *args, **options):
        timeout = options["timeout"]
        job_id = options["recover"]

        if timeout <= 0:
            raise CommandError("--timeout phải lớn hơn 0.")

        if job_id is not None:
            try:
                result = recover_import_job(
                    job_id=job_id,
                    timeout_minutes=timeout,
                )
            except ImportRecoveryError as exc:
                raise CommandError(str(exc)) from exc

            self.stdout.write(
                self.style.SUCCESS(result["message"])
            )
            return

        jobs = find_stale_jobs(timeout_minutes=timeout)

        self.stdout.write(
            self.style.WARNING(
                f"Công việc VALIDATING quá {timeout} phút:"
            )
        )

        found = False

        for job in jobs:
            found = True
            self.stdout.write(
                f"ID={job.pk} | "
                f"Tên={job.name} | "
                f"Bắt đầu={job.started_at}"
            )

        if not found:
            self.stdout.write(
                self.style.SUCCESS(
                    "Không tìm thấy công việc bị gián đoạn."
                )
            )
