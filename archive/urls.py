from django.urls import path
from . import views

app_name = 'archive'

urlpatterns = [
    # Kho lưu trữ
    path(
        '',
        views.archive_list_view,
        name='list'
    ),

    # Khôi phục dữ liệu
    path(
        'restore/<int:content_type_id>/<int:object_id>/',
        views.archive_restore_view,
        name='restore'
    ),

    # Quản lý thú cưng
    path(
        'manage/pets/',
        views.archive_manage_pets_view,
        name='manage_pets'
    ),

    path(
        'pets/<int:pk>/archive/',
        views.archive_pet_view,
        name='archive_pet'
    ),

    # Quản lý chủ nuôi
    path(
        'manage/owners/',
        views.archive_manage_owners_view,
        name='manage_owners'
    ),

    path(
        'owners/<int:pk>/archive/',
        views.archive_owner_view,
        name='archive_owner'
    ),

    # Quản lý bác sĩ
    path(
        'manage/doctors/',
        views.archive_manage_doctors_view,
        name='manage_doctors'
    ),

    path(
        'doctors/<int:pk>/archive/',
        views.archive_doctor_view,
        name='archive_doctor'
    ),

    # Quản lý lễ tân
    path(
        'manage/receptionists/',
        views.archive_manage_receptionists_view,
        name='manage_receptionists'
    ),

    path(
        'receptionists/<int:pk>/archive/',
        views.archive_receptionist_view,
        name='archive_receptionist'
    ),
]