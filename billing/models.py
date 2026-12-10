from django.db import models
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

    def __str__(self):
        return f"Hóa đơn {self.ma_hoa_don}"