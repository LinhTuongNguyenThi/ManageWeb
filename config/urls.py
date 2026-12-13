
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from . import views


urlpatterns = [
    path('admin/', admin.site.urls),

    # Trang chủ
    path('', views.home_view, name='home'),

    # Dashboard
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

    # Nhập dữ liệu
    path('data-import/', include('data_import.urls')),
]


# Phục vụ file MEDIA trong môi trường phát triển
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
