
from django.urls import path

from . import views, import_views


app_name = 'inventory'


urlpatterns = [

    # =================================================
    # TỔNG QUAN KHO
    # =================================================

    path(
        '',
        views.inventory_dashboard_view,
        name='inventory_dashboard'
    ),

    # =================================================
    # QUẢN LÝ THUỐC
    # =================================================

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

    # =================================================
    # QUẢN LÝ LÔ THUỐC
    # =================================================

    path(
        'lots/',
        views.lo_thuoc_list_view,
        name='lo_thuoc_list'
    ),

    path(
        'lots/create/',
        views.lo_thuoc_create_view,
        name='lo_thuoc_create'
    ),

    # =================================================
    # QUẢN LÝ DỊCH VỤ
    # =================================================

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

    # =================================================
    # QUẢN LÝ PHIẾU NHẬP KHO
    # =================================================

    path(
        'receipts/',
        views.phieu_nhap_list_view,
        name='phieu_nhap_list'
    ),

    path(
        'receipts/create/',
        views.phieu_nhap_create_view,
        name='phieu_nhap_create'
    ),

    path(
        'receipts/<int:pk>/',
        views.phieu_nhap_detail_view,
        name='phieu_nhap_detail'
    ),

    path(
        'receipts/<int:pk>/confirm/',
        views.phieu_nhap_confirm_view,
        name='phieu_nhap_confirm'
    ),

    path(
        'receipts/<int:pk>/cancel/',
        views.phieu_nhap_cancel_view,
        name='phieu_nhap_cancel'
    ),

    # =================================================
    # LỊCH SỬ XUẤT KHO
    # =================================================

    path(
        'stock-issues/',
        views.lich_su_xuat_kho_list_view,
        name='lich_su_xuat_kho_list'
    ),


    # =================================================
    # NHẬP DỮ LIỆU EXCEL / CSV
    # =================================================

    path(
        'import/<str:category>/',
        import_views.import_data_view,
        name='import_data'
    ),

    path(
        'import/<str:category>/confirm/',
        import_views.confirm_import_view,
        name='confirm_import'
    ),

    path(
        'import/<str:category>/template/',
        import_views.download_import_template_view,
        name='download_import_template'
    ),
]
