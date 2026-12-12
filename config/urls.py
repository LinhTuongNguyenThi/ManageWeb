
from django.contrib import admin
from django.urls import path, include

from . import views


urlpatterns = [
    path('admin/', admin.site.urls),

    path('', views.home_view, name='home'),

    path('dashboard/', views.dashboard_view, name='dashboard'),

    # Tài khoản
    path('accounts/', include('accounts.urls')),

    # Chủ nuôi và thú cưng
    path('pets/', include('pets.urls')),

    # Lịch hẹn
    path('appointments/', include('appointments.urls')),

    # Lưu trữ
    path('archive/', include('archive.urls')),

    # Bệnh án
    path('medical/', include('medical.urls')),

    # Hóa đơn
    path('billing/', include('billing.urls')),

    # Quản lý kho
    path('inventory/', include('inventory.urls')),
]
