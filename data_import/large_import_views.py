import hashlib
import logging
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render, get_object_or_404
from django.views.decorators.http import require_POST

from .models import ImportJob, ImportFile, ImportBatch, ImportRowError

logger = logging.getLogger(__name__)



# Giới hạn ban đầu: 1GB cho mỗi file.
# Có thể điều chỉnh sau khi kiểm tra dung lượng ổ đĩa và thử nghiệm thực tế.
MAX_LARGE_IMPORT_FILE_SIZE = 1024 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".csv": "CSV",
    ".xlsx": "XLSX",
}

HASH_CHUNK_SIZE = 8 * 1024 * 1024


def _can_import_data(user):
    """
    Chỉ ADMIN và RECEPTIONIST được nhập dữ liệu.
    Superuser cũng được phép.
    """
    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    try:
        return user.profile.role in ["ADMIN", "RECEPTIONIST"]
    except Exception:
        return False


def _calculate_sha256(uploaded_file):
    """
    Tính SHA256 theo từng khối, không đọc toàn bộ file vào RAM.
    """
    digest = hashlib.sha256()

    uploaded_file.seek(0)

    for chunk in uploaded_file.chunks(
        chunk_size=HASH_CHUNK_SIZE
    ):
        digest.update(chunk)

    uploaded_file.seek(0)

    return digest.hexdigest()


@login_required
@require_POST
def upload_large_import_view(request):
    """
    Tiếp nhận file CSV/XLSX lớn.

    Chỉ lưu file và tạo ImportJob/ImportFile.
    Chưa lập batch hoặc nhập dữ liệu vào các bảng nghiệp vụ.
    """

    if not _can_import_data(request.user):
        return redirect("home")

    uploaded_file = request.FILES.get("large_import_file")

    if not uploaded_file:
        messages.error(request, "Vui lòng chọn file cần tải lên.")
        return redirect("data_import:dashboard")

    original_name = Path(uploaded_file.name).name
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        messages.error(
            request,
            "Chỉ chấp nhận file CSV hoặc XLSX."
        )
        return redirect("data_import:dashboard")

    file_size = uploaded_file.size

    if file_size <= 0:
        messages.error(request, "File tải lên đang trống.")
        return redirect("data_import:dashboard")

    if file_size > MAX_LARGE_IMPORT_FILE_SIZE:
        messages.error(
            request,
            "File vượt quá giới hạn dung lượng 1GB."
        )
        return redirect("data_import:dashboard")

    try:
        sha256 = _calculate_sha256(uploaded_file)

        with transaction.atomic():
            job = ImportJob.objects.create(
                name=f"Nhập dữ liệu lớn - {original_name}",
                created_by=request.user,
                status=ImportJob.Status.PENDING,
                configuration={
                    "source": "web_upload",
                    "original_name": original_name,
                },
            )

            import_file = ImportFile(
                job=job,
                original_name=original_name,
                file_format=ALLOWED_EXTENSIONS[extension],
                file_size=file_size,
                sha256=sha256,
                status=ImportFile.Status.UPLOADED,
            )

            import_file.file.save(
                original_name,
                uploaded_file,
                save=True,
            )

        messages.success(
            request,
            "Tải file thành công. File đã được lưu và chờ xử lý."
        )

        logger.info(
            "Large import uploaded: job_id=%s file_id=%s user_id=%s",
            job.pk,
            import_file.pk,
            request.user.pk,
        )

    except (OSError, ValidationError):
        logger.exception("Could not save large import file.")

        messages.error(
            request,
            "Không thể lưu file. Vui lòng kiểm tra dung lượng ổ đĩa hoặc định dạng file."
        )

    except Exception:
        logger.exception("Unexpected large import upload error.")

        messages.error(
            request,
            "Đã xảy ra lỗi khi tiếp nhận file. Vui lòng thử lại."
        )

    return redirect("data_import:dashboard")



@login_required
def large_import_jobs_view(request):
    """
    Danh sách các lần nhập dữ liệu lớn.
    """

    if not _can_import_data(request.user):
        return redirect("home")

    jobs = (
        ImportJob.objects
        .select_related("created_by")
        .prefetch_related("importfile_set")
        .order_by("-created_at")
    )

    return render(
        request,
        "data_import/large_import_jobs.html",
        {
            "jobs": jobs,
        }
    )


@login_required
def large_import_job_detail_view(request, job_id):
    """
    Chi tiết một lần nhập dữ liệu lớn và các file thuộc lần nhập đó.
    """

    if not _can_import_data(request.user):
        return redirect("home")

    job = get_object_or_404(
        ImportJob.objects.prefetch_related("importfile_set"),
        pk=job_id
    )

    files = job.importfile_set.all().order_by("created_at")

    return render(
        request,
        "data_import/large_import_job_detail.html",
        {
            "job": job,
            "files": files,
        }
    )


@login_required
def large_import_batches_view(request, file_id):
    """
    Hiển thị danh sách batch của một ImportFile.
    Phân trang để tránh tải quá nhiều bản ghi.
    """
    if not _can_import_data(request.user):
        return HttpResponseForbidden(
            "Bạn không có quyền xem dữ liệu nhập lớn."
        )

    import_file = get_object_or_404(
        ImportFile.objects.select_related("job"),
        pk=file_id,
    )

    batches = ImportBatch.objects.filter(
        import_file=import_file
    ).order_by("sheet_name", "batch_number")

    paginator = Paginator(batches, 50)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "data_import/large_import_batches.html",
        {
            "import_file": import_file,
            "page_obj": page_obj,
        },
    )

@login_required
def large_import_batch_errors_view(request, batch_id):
    """
    Hiển thị danh sách lỗi của một batch.
    Phân trang để tránh tải quá nhiều lỗi cùng lúc.
    """

    if not _can_import_data(request.user):
        return HttpResponseForbidden(
            "Bạn không có quyền xem lỗi dữ liệu nhập."
        )

    batch = get_object_or_404(
        ImportBatch.objects.select_related(
            "import_file",
            "import_file__job",
        ),
        pk=batch_id,
    )

    errors = ImportRowError.objects.filter(
        batch=batch
    ).order_by("row_number", "id")

    paginator = Paginator(errors, 50)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "data_import/large_import_batch_errors.html",
        {
            "batch": batch,
            "page_obj": page_obj,
        },
    )