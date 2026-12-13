
from django.db import transaction
from django.utils import timezone

from .models import ImportJob, ImportFile, ImportBatch
from .large_import_planner import (
    plan_import_batches,
    ImportPlanningError,
)


class LargeImportPipelineError(Exception):
    """Lỗi trong quá trình điều phối nhập dữ liệu lớn."""


def _claim_import_job(job_id):
    """
    Khóa ImportJob trong transaction để chỉ một worker
    có thể nhận công việc đang ở trạng thái PENDING.
    """
    with transaction.atomic():
        try:
            job = ImportJob.objects.select_for_update().get(pk=job_id)
        except ImportJob.DoesNotExist:
            raise LargeImportPipelineError(
                f"Không tìm thấy ImportJob có ID={job_id}."
            )

        if job.status != "PENDING":
            raise LargeImportPipelineError(
                f"ImportJob #{job_id} không ở trạng thái PENDING. "
                f"Trạng thái hiện tại: {job.status}."
            )

        job.status = "VALIDATING"
        job.started_at = timezone.now()
        job.completed_at = None

        job.save(
            update_fields=[
                "status",
                "started_at",
                "completed_at",
                "updated_at",
            ]
        )

        return job.pk


def _mark_job_failed(job_id):
    ImportJob.objects.filter(pk=job_id).update(
        status="FAILED",
        completed_at=timezone.now(),
    )


def prepare_import_job(job_id, batch_size=5000):
    """
    Chuẩn bị ImportJob:
    1. Nhận công việc bằng cơ chế khóa.
    2. Lập kế hoạch chia batch cho từng file.
    3. Cập nhật tổng số dòng và batch.
    """

    if batch_size <= 0:
        raise LargeImportPipelineError(
            "Batch size phải lớn hơn 0."
        )

    claimed_job_id = _claim_import_job(job_id)

    try:
        files = ImportFile.objects.filter(
            job_id=claimed_job_id
        ).order_by("id")

        total_rows = 0
        total_batches = 0
        file_count = 0

        for import_file in files:
            file_count += 1

            if import_file.status == "UPLOADED":
                result = plan_import_batches(
                    import_file_id=import_file.pk,
                    batch_size=batch_size,
                )

                total_rows += result["total_rows"]
                total_batches += result["total_batches"]

            elif import_file.status == "READY":
                total_rows += import_file.total_rows

                total_batches += ImportBatch.objects.filter(
                    import_file=import_file
                ).count()

            else:
                raise LargeImportPipelineError(
                    f"File {import_file.original_name} "
                    f"không thể xử lý ở trạng thái "
                    f"{import_file.status}."
                )

        if file_count == 0:
            raise LargeImportPipelineError(
                "ImportJob chưa có file dữ liệu."
            )

        ImportJob.objects.filter(pk=claimed_job_id).update(
            total_rows=total_rows,
            processed_rows=0,
            success_rows=0,
            error_rows=0,
            status="READY",
        )

        return {
            "job_id": claimed_job_id,
            "total_rows": total_rows,
            "total_batches": total_batches,
            "status": "READY",
        }

    except Exception as exc:
        _mark_job_failed(claimed_job_id)

        if isinstance(exc, LargeImportPipelineError):
            raise

        if isinstance(exc, ImportPlanningError):
            raise LargeImportPipelineError(
                "Không thể lập kế hoạch chia batch cho dữ liệu."
            ) from exc

        raise LargeImportPipelineError(
            "Đã xảy ra lỗi khi chuẩn bị dữ liệu nhập lớn."
        ) from exc
