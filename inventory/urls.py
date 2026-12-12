
from django.urls import path
from . import views

app_name = 'inventory'

urlpatterns = [

    # Tổng quan kho
    path(
        '',
        views.inventory_dashboard_view,
        name='dashboard'
    ),

    # Quản lý thuốc
    path(
        'medicines/',
        views.thuoc_list_view,
        name='thuoc_list'
    ),

    path(
        'medicines/create/',
        views.thuoc_create_view,
        name='thuoc_create'
    ),

    path(
        'medicines/<int:pk>/edit/',
        views.thuoc_edit_view,
        name='thuoc_edit'
    ),

    # Quản lý dịch vụ
    path(
        'services/',
        views.dich_vu_list_view,
        name='dich_vu_list'
    ),

    path(
        'services/create/',
        views.dich_vu_create_view,
        name='dich_vu_create'
    ),

    path(
        'services/<int:pk>/edit/',
        views.dich_vu_edit_view,
        name='dich_vu_edit'
    ),
]
