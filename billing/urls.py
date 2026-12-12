
from django.urls import path
from . import views

app_name = 'billing'

urlpatterns = [
    # Danh sách hóa đơn
    path(
        '',
        views.hoa_don_list_view,
        name='list'
    ),

    # Lập hóa đơn từ bệnh án
    path(
        'create/<int:benh_an_id>/',
        views.hoa_don_create_view,
        name='create'
    ),

    # Chi tiết hóa đơn
    path(
        '<int:pk>/',
        views.hoa_don_detail_view,
        name='detail'
    ),

    # Xác nhận thanh toán
    path(
        '<int:pk>/payment/',
        views.hoa_don_payment_view,
        name='payment'
    ),

    # Hủy hóa đơn
    path(
        '<int:pk>/cancel/',
        views.hoa_don_cancel_view,
        name='cancel'
    ),
]
