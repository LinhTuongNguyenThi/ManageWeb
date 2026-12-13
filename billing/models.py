
from django.db import models
from django.db.models import F, Q
from medical.models import BenhAn
from accounts.models import LeTan


class HoaDon(models.Model):

    PHUONG_THUC_CHOICES = [
        ('TIEN_MAT', 'Tiền mặt'),
        ('CHUYEN_KHOAN', 'Chuyển khoản'),
        ('THE', 'Thẻ ngân hàng'),
    ]

    TRANG_THAI_CHOICES = [
        ('CHUA_THANH_TOAN', 'Chưa thanh toán'),
        ('DA_THANH_TOAN', 'Đã thanh toán'),
        ('DA_HUY', 'Đã hủy'),
    ]

    ma_hoa_don = models.BigAutoField(
        primary_key=True,
        db_column='MaHoaDon'
    )

    benh_an = models.ForeignKey(
        BenhAn,
        on_delete=models.PROTECT,
        related_name='hoa_dons',
        db_column='MaBenhAn'
    )

    le_tan = models.ForeignKey(
        LeTan,
        on_delete=models.PROTECT,
        related_name='hoa_dons',
        db_column='MaLeTan'
    )

    ngay_lap = models.DateTimeField(
        db_column='NgayLap',
        auto_now_add=True
    )

    tong_tien = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        db_column='TongTien'
    )

    phuong_thuc_thanh_toan = models.CharField(
        max_length=30,
        choices=PHUONG_THUC_CHOICES,
        db_column='PhuongThucThanhToan'
    )

    trang_thai_thanh_toan = models.CharField(
        max_length=30,
        choices=TRANG_THAI_CHOICES,
        default='CHUA_THANH_TOAN',
        db_column='TrangThaiThanhToan'
    )

    class Meta:
        db_table = 'HOA_DON'
        verbose_name = 'Hóa đơn'
        verbose_name_plural = 'Hóa đơn'
        ordering = ['-ngay_lap']

        constraints = [
            models.UniqueConstraint(
                fields=['benh_an'],
                condition=~Q(trang_thai_thanh_toan='DA_HUY'),
                name='unique_hoa_don_dang_hoat_dong'
            ),
            models.CheckConstraint(
                condition=Q(tong_tien__gte=0),
                name='ck_hoa_don_tong_tien_khong_am'
            ),
        ]

    def __str__(self):
        return f"Hóa đơn {self.ma_hoa_don}"


class ChiTietHoaDon(models.Model):

    LOAI_HANG_CHOICES = [
        ('THUOC', 'Thuốc'),
        ('DICH_VU', 'Dịch vụ'),
    ]

    ma_chi_tiet_hoa_don = models.BigAutoField(
        primary_key=True,
        db_column='MaChiTietHoaDon'
    )

    hoa_don = models.ForeignKey(
        HoaDon,
        on_delete=models.CASCADE,
        related_name='chi_tiets',
        db_column='MaHoaDon'
    )

    loai_hang = models.CharField(
        max_length=20,
        choices=LOAI_HANG_CHOICES,
        db_column='LoaiHang'
    )

    ten_hang = models.CharField(
        max_length=200,
        db_column='TenHang'
    )

    don_vi_tinh = models.CharField(
        max_length=50,
        blank=True,
        default='',
        db_column='DonViTinh'
    )

    so_luong = models.PositiveIntegerField(
        db_column='SoLuong'
    )

    don_gia = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGia'
    )

    thanh_tien = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        db_column='ThanhTien'
    )

    class Meta:
        db_table = 'CHI_TIET_HOA_DON'
        verbose_name = 'Chi tiết hóa đơn'
        verbose_name_plural = 'Chi tiết hóa đơn'
        ordering = ['ma_chi_tiet_hoa_don']

        constraints = [
            models.CheckConstraint(
                condition=Q(so_luong__gte=1),
                name='ck_cthd_so_luong_duong'
            ),
            models.CheckConstraint(
                condition=Q(don_gia__gte=0),
                name='ck_cthd_don_gia_khong_am'
            ),
            models.CheckConstraint(
                condition=Q(thanh_tien__gte=0),
                name='ck_cthd_thanh_tien_khong_am'
            ),
            models.CheckConstraint(
                condition=Q(thanh_tien=F('so_luong') * F('don_gia')),
                name='ck_cthd_thanh_tien_chinh_xac'
            ),
        ]

    def __str__(self):
        return f'{self.ten_hang} - Hóa đơn {self.hoa_don_id}'
