
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import ImportJob, ImportFile, ImportBatch


class ImportRecoveryError(Exception):
    """Lỗi khi khôi phục công việc nhập dữ liệu."""


def find_stale_jobs(timeout_minutes=30):
    """
    Tìm những công việc VALIDATING đã quá thời gian quy định.
    Chỉ tìm kiếm, không tự động thay đổi trạng thái.
    """
    if timeout_minutes <= 0:
        raise ImportRecoveryError(
            "Thời gian timeout phải lớn hơn 0."
        )

    deadline = timezone.now() - timedelta(
        minutes=timeout_minutes
    )

    return ImportJob.objects.filter(
        status="VALIDATING",
        started_at__lt=deadline,
    ).order_by("started_at")


def recover_import_job(job_id, timeout_minutes=30):
    """
    Đưa công việc bị gián đoạn về FAILED để quản trị viên
    kiểm tra trước khi quyết định xử lý lại.
    """

    if timeout_minutes <= 0:
        raise ImportRecoveryError(
            "Thời gian timeout phải lớn hơn 0."
        )

    deadline = timezone.now() - timedelta(
        minutes=timeout_minutes
    )

    with transaction.atomic():
        try:
            job = ImportJob.objects.select_for_update().get(
                pk=job_id
            )
        except ImportJob.DoesNotExist:
            raise ImportRecoveryError(
                f"Không tìm thấy ImportJob #{job_id}."
            )

        if job.status != "VALIDATING":
            raise ImportRecoveryError(
                f"ImportJob #{job_id} không ở trạng thái VALIDATING."
            )

        if not job.started_at or job.started_at >= deadline:
            raise ImportRecoveryError(
                "Công việc chưa vượt quá thời gian timeout."
            )

        files = ImportFile.objects.filter(job=job)

        running_batches = ImportBatch.objects.filter(
            import_file__in=files,
            status="RUNNING",
        ).exists()

        if running_batches:
            raise ImportRecoveryError(
                "Vẫn còn batch RUNNING. Cần kiểm tra worker trước."
            )

        job.status = "FAILED"
        job.completed_at = timezone.now()

        job.save(
            update_fields=[
                "status",
                "completed_at",
                "updated_at",
            ]
        )

        return {
            "job_id": job.pk,
            "status": job.status,
            "message": (
                "Đã đánh dấu công việc gián đoạn là FAILED. "
                "Cần kiểm tra trước khi chạy lại."
            ),
        }
