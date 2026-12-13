
from django.urls import path

from . import views
from . import large_import_views


app_name = 'data_import'


urlpatterns = [
    # Dashboard nhập dữ liệu
    path(
        '',
        views.import_dashboard_view,
        name='dashboard'
    ),

    # ==========================================
    # NHẬP DỮ LIỆU NHỎ - GIỮ NGUYÊN
    # ==========================================

    path(
        'template/customer-pet/',
        views.download_customer_pet_template,
        name='download_customer_pet_template'
    ),

    path(
        'upload/customer-pet/',
        views.upload_customer_pet_view,
        name='upload_customer_pet'
    ),

    path(
        'confirm/customer-pet/',
        views.confirm_customer_pet_import_view,
        name='confirm_customer_pet_import'
    ),

    # ==========================================
    # NHẬP DỮ LIỆU LỚN
    # ==========================================

    path(
        'upload/large/',
        large_import_views.upload_large_import_view,
        name='upload_large_import'
    ),


    # Danh sách các lần nhập dữ liệu lớn
    path(
        'large/jobs/',
        large_import_views.large_import_jobs_view,
        name='large_import_jobs'
    ),

    # Chi tiết một lần nhập dữ liệu lớn
    path(
        'large/jobs/<int:job_id>/',
        large_import_views.large_import_job_detail_view,
        name='large_import_job_detail'
    ),

    path(
        'large/files/<int:file_id>/batches/',
        large_import_views.large_import_batches_view,
        name='large_import_batches',
    ),

    path(
        'large/batches/<int:batch_id>/errors/',
        large_import_views.large_import_batch_errors_view,
        name='large_import_batch_errors',
    ),
]
