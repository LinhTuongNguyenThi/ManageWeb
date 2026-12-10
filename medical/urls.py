
from django.urls import path
from . import views

app_name = 'medical'

urlpatterns = [
    # Danh sách bệnh án
    path('', views.benh_an_list_view, name='list'),

    # Tạo bệnh án từ lịch hẹn
    path(
        'create/<int:appointment_id>/',
        views.benh_an_create_view,
        name='create'
    ),

    # Chi tiết bệnh án
    path(
        '<int:pk>/',
        views.benh_an_detail_view,
        name='detail'
    ),

    # Thêm thuốc vào bệnh án
    path(
        '<int:pk>/medicine/add/',
        views.don_thuoc_add_view,
        name='medicine_add'
    ),

    # Thêm dịch vụ vào bệnh án
    path(
        '<int:pk>/service/add/',
        views.dich_vu_add_view,
        name='service_add'
    ),
]
