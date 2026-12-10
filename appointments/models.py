from django.db import models
from pets.models import ThuCung
from accounts.models import BacSi, LeTan


class LichHen(models.Model):

    TRANG_THAI_CHOICES = [
        ('CHO_XAC_NHAN', 'Chờ xác nhận'),
        ('DA_XAC_NHAN', 'Đã xác nhận'),
        ('DA_HUY', 'Đã hủy'),
        ('HOAN_THANH', 'Hoàn thành'),
    ]

    ma_lich_hen = models.BigAutoField(
        primary_key=True,
        db_column='MaLichHen'
    )

    thu_cung = models.ForeignKey(
        ThuCung,
        on_delete=models.PROTECT,
        related_name='lich_hens',
        db_column='MaThuCung'
    )

    bac_si = models.ForeignKey(
        BacSi,
        on_delete=models.PROTECT,
        related_name='lich_hens',
        db_column='MaBacSi',
        blank=True,
        null=True
    )

    le_tan = models.ForeignKey(
        LeTan,
        on_delete=models.PROTECT,
        related_name='lich_hens_duyet',
        db_column='MaLeTan',
        blank=True,
        null=True
    )

    ngay_gio_hen = models.DateTimeField(
        db_column='NgayGioHen'
    )

    ly_do_kham = models.TextField(
        db_column='LyDoKham'
    )

    trang_thai = models.CharField(
        max_length=30,
        choices=TRANG_THAI_CHOICES,
        default='CHO_XAC_NHAN',
        db_column='TrangThai'
    )

    class Meta:
        db_table = 'LICH_HEN'
        verbose_name = 'Lịch hẹn'
        verbose_name_plural = 'Lịch hẹn'
        ordering = ['-ngay_gio_hen']

    def __str__(self):
        return f"Lịch hẹn {self.ma_lich_hen} - {self.thu_cung.ten_thu_cung}"