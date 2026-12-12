from django.urls import path
from . import views

app_name = 'pets'

urlpatterns = [
    # Quản lý khách hàng
    path(
        'customers/',
        views.customer_list_view,
        name='customer_list'
    ),

    path(
        'customers/create/',
        views.customer_create_view,
        name='customer_create'
    ),
    path(
        'customers/<int:pk>/edit/',
        views.customer_update_view,
        name='customer_update'
    ),

    path(
        'customers/<int:pk>/',
        views.customer_detail_view,
        name='customer_detail'
    ),

    # Hồ sơ chủ nuôi dành cho khách hàng
    path('profile/', views.owner_profile_view, name='owner_profile'),

    # Danh sách thú cưng
    path('', views.pet_list_view, name='pet_list'),

    # Thêm thú cưng
    path('create/', views.pet_create_view, name='pet_create'),

    # Chỉnh sửa thú cưng
    path('<int:pk>/edit/', views.pet_update_view, name='pet_update'),
]