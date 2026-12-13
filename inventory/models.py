
from django.db import models
from django.db.models import Q
from django.utils import timezone


# =====================================================
# 1. THUỐC
# =====================================================

class Thuoc(models.Model):

    ma_thuoc = models.BigAutoField(
        primary_key=True,
        db_column='MaThuoc'
    )

    ten_thuoc = models.CharField(
        max_length=150,
        db_column='TenThuoc'
    )

    don_vi_tinh = models.CharField(
        max_length=50,
        db_column='DonViTinh'
    )

    don_gia = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGia'
    )

    so_luong_ton = models.PositiveIntegerField(
        db_column='SoLuongTon'
    )

    # Hạn sử dụng được quản lý chi tiết ở từng lô thuốc.
    # Trường này được giữ lại để tương thích với cấu trúc hiện tại.
    han_su_dung = models.DateField(
        db_column='HanSuDung',
        null=True,
        blank=True
    )

    class Meta:
        db_table = 'THUOC'
        verbose_name = 'Thuốc'
        verbose_name_plural = 'Thuốc'
        ordering = ['ten_thuoc']

    def __str__(self):
        return self.ten_thuoc


# =====================================================
# 2. DỊCH VỤ
# =====================================================

class DichVu(models.Model):

    ma_dich_vu = models.BigAutoField(
        primary_key=True,
        db_column='MaDichVu'
    )

    ten_dich_vu = models.CharField(
        max_length=150,
        db_column='TenDichVu'
    )

    don_gia = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGia'
    )

    mo_ta = models.TextField(
        db_column='MoTa',
        blank=True,
        null=True
    )

    loai_dich_vu = models.CharField(
        max_length=100,
        db_column='LoaiDichVu'
    )

    class Meta:
        db_table = 'DICH_VU'
        verbose_name = 'Dịch vụ'
        verbose_name_plural = 'Dịch vụ'
        ordering = ['ten_dich_vu']

    def __str__(self):
        return self.ten_dich_vu


# =====================================================
# 3. PHIẾU NHẬP KHO
# =====================================================

class PhieuNhap(models.Model):

    TRANG_THAI_CHOICES = [
        ('NHAP', 'Đang lập'),
        ('DA_XAC_NHAN', 'Đã xác nhận'),
        ('DA_HUY', 'Đã hủy'),
    ]

    ma_phieu_nhap = models.BigAutoField(
        primary_key=True,
        db_column='MaPhieuNhap'
    )

    ngay_nhap = models.DateTimeField(
        default=timezone.now,
        db_column='NgayNhap'
    )

    profile = models.ForeignKey(
        'accounts.Profile',
        on_delete=models.PROTECT,
        related_name='phieu_nhaps',
        db_column='MaProfile'
    )

    tong_tien_nhap = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        db_column='TongTienNhap'
    )

    trang_thai = models.CharField(
        max_length=20,
        choices=TRANG_THAI_CHOICES,
        default='NHAP',
        db_column='TrangThai'
    )

    ghi_chu = models.TextField(
        blank=True,
        null=True,
        db_column='GhiChu'
    )

    class Meta:
        db_table = 'PHIEU_NHAP'
        verbose_name = 'Phiếu nhập kho'
        verbose_name_plural = 'Phiếu nhập kho'
        ordering = ['-ngay_nhap']

        constraints = [
            models.CheckConstraint(
                condition=Q(tong_tien_nhap__gte=0),
                name='ck_phieu_nhap_tong_tien'
            )
        ]

    def __str__(self):
        return f"Phiếu nhập #{self.ma_phieu_nhap}"


# =====================================================
# 4. LÔ THUỐC
# =====================================================

class LoThuoc(models.Model):

    ma_lo_thuoc = models.BigAutoField(
        primary_key=True,
        db_column='MaLoThuoc'
    )

    thuoc = models.ForeignKey(
        Thuoc,
        on_delete=models.PROTECT,
        related_name='cac_lo_thuoc',
        db_column='MaThuoc'
    )

    so_lo = models.CharField(
        max_length=100,
        db_column='SoLo'
    )

    ngay_san_xuat = models.DateField(
        blank=True,
        null=True,
        db_column='NgaySanXuat'
    )

    # Hạn sử dụng bắt buộc đối với từng lô thuốc.
    han_su_dung = models.DateField(
        db_column='HanSuDung'
    )

    so_luong_con_lai = models.PositiveIntegerField(
        default=0,
        db_column='SoLuongConLai'
    )

    class Meta:
        db_table = 'LO_THUOC'
        verbose_name = 'Lô thuốc'
        verbose_name_plural = 'Lô thuốc'
        ordering = ['han_su_dung', 'ma_lo_thuoc']

        constraints = [
            models.UniqueConstraint(
                fields=['thuoc', 'so_lo'],
                name='uq_lo_thuoc_so_lo'
            ),
            models.CheckConstraint(
                condition=Q(so_luong_con_lai__gte=0),
                name='ck_lo_thuoc_so_luong'
            )
        ]

    def clean(self):
        super().clean()

        if (
            self.ngay_san_xuat
            and self.ngay_san_xuat > self.han_su_dung
        ):
            from django.core.exceptions import ValidationError

            raise ValidationError({
                'han_su_dung': 'Hạn sử dụng phải sau ngày sản xuất.'
            })

    def __str__(self):
        return f"{self.thuoc.ten_thuoc} - Lô {self.so_lo}"


# =====================================================
# 5. CHI TIẾT PHIẾU NHẬP
# =====================================================

class ChiTietPhieuNhap(models.Model):

    ma_chi_tiet_nhap = models.BigAutoField(
        primary_key=True,
        db_column='MaChiTietNhap'
    )

    phieu_nhap = models.ForeignKey(
        PhieuNhap,
        on_delete=models.PROTECT,
        related_name='chi_tiet',
        db_column='MaPhieuNhap'
    )

    lo_thuoc = models.ForeignKey(
        LoThuoc,
        on_delete=models.PROTECT,
        related_name='chi_tiet_phieu_nhap',
        db_column='MaLoThuoc'
    )

    so_luong_nhap = models.PositiveIntegerField(
        db_column='SoLuongNhap'
    )

    don_gia_nhap = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGiaNhap'
    )

    class Meta:
        db_table = 'CHI_TIET_PHIEU_NHAP'
        verbose_name = 'Chi tiết phiếu nhập'
        verbose_name_plural = 'Chi tiết phiếu nhập'

        constraints = [
            models.UniqueConstraint(
                fields=['phieu_nhap', 'lo_thuoc'],
                name='uq_ct_nhap_phieu_lo'
            ),
            models.CheckConstraint(
                condition=Q(so_luong_nhap__gt=0),
                name='ck_ct_nhap_so_luong'
            ),
            models.CheckConstraint(
                condition=Q(don_gia_nhap__gte=0),
                name='ck_ct_nhap_don_gia'
            )
        ]

    def __str__(self):
        return (
            f"{self.phieu_nhap} - "
            f"{self.lo_thuoc} - "
            f"{self.so_luong_nhap}"
        )

    @property
    def thanh_tien(self):
        return self.so_luong_nhap * self.don_gia_nhap


# =====================================================
# 6. LỊCH SỬ XUẤT KHO
# =====================================================

class LichSuXuatKho(models.Model):

    LY_DO_XUAT_CHOICES = [
        ('KE_DON', 'Xuất theo đơn thuốc'),
        ('HONG_HUY', 'Thuốc hỏng hoặc tiêu hủy'),
        ('DIEU_CHINH', 'Điều chỉnh giảm tồn kho'),
    ]

    ma_xuat_kho = models.BigAutoField(
        primary_key=True,
        db_column='MaXuatKho'
    )

    lo_thuoc = models.ForeignKey(
        LoThuoc,
        on_delete=models.PROTECT,
        related_name='lich_su_xuat',
        db_column='MaLoThuoc'
    )

    don_thuoc = models.ForeignKey(
        'medical.DonThuoc',
        on_delete=models.PROTECT,
        related_name='lich_su_xuat',
        db_column='MaDonThuoc',
        blank=True,
        null=True
    )

    profile = models.ForeignKey(
        'accounts.Profile',
        on_delete=models.PROTECT,
        related_name='lich_su_xuat_khos',
        db_column='MaProfile'
    )

    so_luong_xuat = models.PositiveIntegerField(
        db_column='SoLuongXuat'
    )

    ngay_xuat = models.DateTimeField(
        default=timezone.now,
        db_column='NgayXuat'
    )

    ly_do_xuat = models.CharField(
        max_length=20,
        choices=LY_DO_XUAT_CHOICES,
        db_column='LyDoXuat'
    )

    ghi_chu = models.TextField(
        blank=True,
        null=True,
        db_column='GhiChu'
    )

    class Meta:
        db_table = 'LICH_SU_XUAT_KHO'
        verbose_name = 'Lịch sử xuất kho'
        verbose_name_plural = 'Lịch sử xuất kho'
        ordering = ['-ngay_xuat']

        constraints = [
            models.CheckConstraint(
                condition=Q(so_luong_xuat__gt=0),
                name='ck_xuat_kho_so_luong'
            )
        ]

    def clean(self):
        super().clean()

        from django.core.exceptions import ValidationError

        if self.ly_do_xuat == 'KE_DON' and not self.don_thuoc_id:
            raise ValidationError({
                'don_thuoc': (
                    'Xuất thuốc theo đơn phải liên kết '
                    'với dòng kê đơn.'
                )
            })

        if self.ly_do_xuat != 'KE_DON' and self.don_thuoc_id:
            raise ValidationError({
                'don_thuoc': (
                    'Chỉ xuất theo đơn mới được liên kết '
                    'với dòng kê đơn.'
                )
            })

    def __str__(self):
        return (
            f"Xuất kho #{self.ma_xuat_kho} - "
            f"{self.lo_thuoc} - "
            f"{self.so_luong_xuat}"
        )
