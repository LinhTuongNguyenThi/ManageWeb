from django.contrib import admin
from .models import HoaDon


@admin.register(HoaDon)
class HoaDonAdmin(admin.ModelAdmin):

    list_display = (
        'ma_hoa_don',
        'benh_an',
        'le_tan',
        'ngay_lap',
        'tong_tien',
        'phuong_thuc_thanh_toan',
        'trang_thai_thanh_toan',
    )

    search_fields = (
        'ma_hoa_don',
        'benh_an__chan_doan',
        'le_tan__ho_ten',
    )

    list_filter = (
        'phuong_thuc_thanh_toan',
        'trang_thai_thanh_toan',
        'ngay_lap',
    )

    readonly_fields = ('ngay_lap',)