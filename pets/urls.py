from django.urls import path
from . import views

app_name = 'pets'

urlpatterns = [
    # Hồ sơ chủ nuôi
    path('profile/', views.owner_profile_view, name='owner_profile'),

    # Danh sách thú cưng
    path('', views.pet_list_view, name='pet_list'),

    # Thêm thú cưng
    path('create/', views.pet_create_view, name='pet_create'),

    # Chỉnh sửa thú cưng
    path('<int:pk>/edit/', views.pet_update_view, name='pet_update'),
]