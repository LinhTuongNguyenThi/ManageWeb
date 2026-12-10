from django.contrib import admin
from .models import Thuoc, DichVu


@admin.register(Thuoc)
class ThuocAdmin(admin.ModelAdmin):
    list_display = (
        'ma_thuoc',
        'ten_thuoc',
        'don_vi_tinh',
        'don_gia',
        'so_luong_ton',
        'han_su_dung',
    )

    search_fields = ('ten_thuoc',)
    list_filter = ('han_su_dung',)


@admin.register(DichVu)
class DichVuAdmin(admin.ModelAdmin):
    list_display = (
        'ma_dich_vu',
        'ten_dich_vu',
        'don_gia',
        'loai_dich_vu',
    )

    search_fields = ('ten_dich_vu',)
    list_filter = ('loai_dich_vu',)