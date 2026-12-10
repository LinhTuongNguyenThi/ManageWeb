from django.contrib import admin
from .models import ChuNuoi, ThuCung


@admin.register(ChuNuoi)
class ChuNuoiAdmin(admin.ModelAdmin):
    list_display = (
        'ma_chu_nuoi',
        'ho_ten',
        'so_dien_thoai',
        'email',
        'dia_chi',
    )

    search_fields = (
        'ho_ten',
        'so_dien_thoai',
        'email',
    )


@admin.register(ThuCung)
class ThuCungAdmin(admin.ModelAdmin):
    list_display = (
        'ma_thu_cung',
        'ten_thu_cung',
        'loai',
        'giong',
        'gioi_tinh',
        'chu_nuoi',
    )

    list_filter = ('loai', 'gioi_tinh')

    search_fields = (
        'ten_thu_cung',
        'chu_nuoi__ho_ten',
    )