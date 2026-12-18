
from django.urls import path

from . import views
from . import large_import_views


app_name = "data_import"


urlpatterns = [
    # ==========================================
    # DASHBOARD
    # ==========================================

    path(
        "",
        views.import_dashboard_view,
        name="dashboard",
    ),

    # ==========================================
    # NHẬP DỮ LIỆU NHỎ - GIỮ TƯƠNG THÍCH
    # ==========================================

    path(
        "template/customer-pet/",
        views.download_customer_pet_template,
        name="download_customer_pet_template",
    ),

    path(
        "upload/customer-pet/",
        views.upload_customer_pet_view,
        name="upload_customer_pet",
    ),

    path(
        "confirm/customer-pet/",
        views.confirm_customer_pet_import_view,
        name="confirm_customer_pet_import",
    ),

    # ==========================================
    # TẢI FILE VÀ QUẢN LÝ ĐỢT NHẬP LỚN
    # ==========================================

    path(
        "upload/large/",
        large_import_views.upload_large_import_view,
        name="upload_large_import",
    ),

    path(
        "large/jobs/",
        large_import_views.large_import_jobs_view,
        name="large_import_jobs",
    ),

    path(
        "large/jobs/<int:job_id>/",
        large_import_views.large_import_job_detail_view,
        name="large_import_job_detail",
    ),

    path(
        "large/jobs/<int:job_id>/prepare/",
        large_import_views.prepare_large_import_job_view,
        name="prepare_large_import_job",
    ),

    path(
        "large/jobs/<int:job_id>/run/",
        large_import_views.run_large_import_job_view,
        name="run_large_import_job",
    ),

    path(
        "large/jobs/<int:job_id>/report/",
        large_import_views.large_import_job_detail_view,
        {"report": True},
        name="large_import_job_report",
    ),

    # ==========================================
    # QUẢN LÝ FILE
    # ==========================================

    path(
        "large/files/<int:file_id>/",
        large_import_views.large_import_file_detail_view,
        name="large_import_file_detail",
    ),

    path(
        "large/files/<int:file_id>/download/",
        large_import_views.download_large_import_file_view,
        name="download_large_import_file",
    ),

    path(
        "large/files/<int:file_id>/batches/",
        large_import_views.large_import_batches_view,
        name="large_import_batches",
    ),

    path(
        "large/files/<int:file_id>/references/",
        large_import_views.large_import_references_view,
        name="large_import_references",
    ),

    path(
        "large/files/<int:file_id>/duplicates/",
        large_import_views.large_import_duplicates_view,
        name="large_import_duplicates",
    ),

    # ==========================================
    # BATCH VÀ LỖI
    # ==========================================

    path(
        "large/batches/<int:batch_id>/errors/",
        large_import_views.large_import_batch_errors_view,
        name="large_import_batch_errors",
    ),
]
