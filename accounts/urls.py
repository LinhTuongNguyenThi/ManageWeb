from django.urls import path
from . import views

from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy

app_name = 'accounts'

urlpatterns = [
    # Tài khoản
    path('register/', views.register_view, name='register'),
    path(
        'verify-otp/',
        views.verify_otp_view,
        name='verify_otp'
    ),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('users/', views.user_list_view, name='user_list'),


    # Đổi mật khẩu
    path(
        'password-change/',
        views.password_change_view,
        name='password_change'
    ),
    path(
        'password-change/done/',
        views.password_change_done_view,
        name='password_change_done'
    ),

    # Quản lý bác sĩ
    path('doctors/', views.doctor_list_view, name='doctor_list'),
    path('doctors/create/', views.doctor_create_view, name='doctor_create'),
    path(
        'doctors/<int:pk>/edit/',
        views.doctor_edit_view,
        name='doctor_edit'
    ),


        # Quản lý lễ tân
    path(
        'receptionists/',
        views.receptionist_list_view,
        name='receptionist_list'
    ),
    path(
        'receptionists/create/',
        views.receptionist_create_view,
        name='receptionist_create'
    ),
    path(
        'receptionists/<int:pk>/edit/',
        views.receptionist_edit_view,
        name='receptionist_edit'
    ),


    # Khóa và mở khóa tài khoản
    path(
        'users/<int:pk>/lock/',
        views.user_lock_view,
        name='user_lock'
    ),
    path(
        'users/<int:pk>/unlock/',
        views.user_unlock_view,
        name='user_unlock'
    ),

    # Quên và đặt lại mật khẩu
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='accounts/password_reset.html',
            email_template_name='accounts/password_reset_email.html',
            subject_template_name='accounts/password_reset_subject.txt',
            success_url=reverse_lazy('accounts:password_reset_done'),
        ),
        name='password_reset'
    ),

    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='accounts/password_reset_done.html',
        ),
        name='password_reset_done'
    ),

    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='accounts/password_reset_confirm.html',
            success_url=reverse_lazy('accounts:password_reset_complete'),
        ),
        name='password_reset_confirm'
    ),

    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='accounts/password_reset_complete.html',
        ),
        name='password_reset_complete'
    ),
    
]