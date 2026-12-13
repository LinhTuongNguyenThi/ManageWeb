from django.contrib import admin
from .models import BenhAn, DonThuoc, ChiTietDichVu


class DonThuocInline(admin.TabularInline):
    model = DonThuoc
    extra = 1


class ChiTietDichVuInline(admin.TabularInline):
    model = ChiTietDichVu
    extra = 1


@admin.register(BenhAn)
class BenhAnAdmin(admin.ModelAdmin):
    list_display = (
        'ma_benh_an',
        'lich_hen',
        'ngay_kham',
        'chan_doan',
    )

    search_fields = (
        'chan_doan',
        'trieu_chung',
    )

    list_filter = ('ngay_kham',)

    inlines = [
        DonThuocInline,
        ChiTietDichVuInline,
    ]


@admin.register(DonThuoc)
class DonThuocAdmin(admin.ModelAdmin):

    list_display = (
        'ma_don_thuoc',
        'benh_an',
        'thuoc',
        'so_luong',
    )

    search_fields = (
        'thuoc__ten_thuoc',
        'benh_an__ma_benh_an',
    )

    list_filter = (
        'thuoc',
    )


@admin.register(ChiTietDichVu)
class ChiTietDichVuAdmin(admin.ModelAdmin):
    list_display = (
        'ma_chi_tiet_dich_vu',
        'benh_an',
        'dich_vu',
        'so_luong',
        'don_gia_ap_dung',
    )