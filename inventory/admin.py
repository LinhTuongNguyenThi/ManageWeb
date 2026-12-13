
from django.contrib import admin

from .models import (
    Thuoc,
    DichVu,
    PhieuNhap,
    LoThuoc,
    ChiTietPhieuNhap,
    LichSuXuatKho,
)


# =====================================================
# THUỐC
# =====================================================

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

    search_fields = (
        'ten_thuoc',
    )

    list_filter = (
        'han_su_dung',
    )

    ordering = (
        'ten_thuoc',
    )


# =====================================================
# DỊCH VỤ
# =====================================================

@admin.register(DichVu)
class DichVuAdmin(admin.ModelAdmin):

    list_display = (
        'ma_dich_vu',
        'ten_dich_vu',
        'loai_dich_vu',
        'don_gia',
    )

    search_fields = (
        'ten_dich_vu',
        'loai_dich_vu',
    )

    list_filter = (
        'loai_dich_vu',
    )


# =====================================================
# LÔ THUỐC
# =====================================================

@admin.register(LoThuoc)
class LoThuocAdmin(admin.ModelAdmin):

    list_display = (
        'ma_lo_thuoc',
        'thuoc',
        'so_lo',
        'ngay_san_xuat',
        'han_su_dung',
        'so_luong_con_lai',
    )

    search_fields = (
        'thuoc__ten_thuoc',
        'so_lo',
    )

    list_filter = (
        'han_su_dung',
    )

    autocomplete_fields = (
        'thuoc',
    )

    ordering = (
        'han_su_dung',
    )


# =====================================================
# CHI TIẾT PHIẾU NHẬP
# =====================================================

class ChiTietPhieuNhapInline(admin.TabularInline):

    model = ChiTietPhieuNhap
    extra = 1

    autocomplete_fields = (
        'lo_thuoc',
    )

    fields = (
        'lo_thuoc',
        'so_luong_nhap',
        'don_gia_nhap',
    )


# =====================================================
# PHIẾU NHẬP
# =====================================================

@admin.register(PhieuNhap)
class PhieuNhapAdmin(admin.ModelAdmin):

    list_display = (
        'ma_phieu_nhap',
        'ngay_nhap',
        'profile',
        'tong_tien_nhap',
        'trang_thai',
    )

    search_fields = (
        'profile__user__username',
        'profile__user__first_name',
        'profile__user__last_name',
    )

    list_filter = (
        'trang_thai',
        'ngay_nhap',
    )

    autocomplete_fields = (
        'profile',
    )

    readonly_fields = (
        'ngay_nhap',
    )

    inlines = (
        ChiTietPhieuNhapInline,
    )

    ordering = (
        '-ngay_nhap',
    )


# =====================================================
# LỊCH SỬ XUẤT KHO
# =====================================================

@admin.register(LichSuXuatKho)
class LichSuXuatKhoAdmin(admin.ModelAdmin):

    list_display = (
        'ma_xuat_kho',
        'lo_thuoc',
        'don_thuoc',
        'profile',
        'so_luong_xuat',
        'ngay_xuat',
        'ly_do_xuat',
    )

    search_fields = (
        'lo_thuoc__thuoc__ten_thuoc',
        'lo_thuoc__so_lo',
        'profile__user__username',
    )

    list_filter = (
        'ly_do_xuat',
        'ngay_xuat',
    )

    autocomplete_fields = (
        'lo_thuoc',
        'don_thuoc',
        'profile',
    )

    readonly_fields = (
        'ngay_xuat',
    )

    ordering = (
        '-ngay_xuat',
    )
