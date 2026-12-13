
from django.db import models
from appointments.models import LichHen
from inventory.models import Thuoc, DichVu


class BenhAn(models.Model):

    ma_benh_an = models.BigAutoField(
        primary_key=True,
        db_column='MaBenhAn'
    )

    lich_hen = models.OneToOneField(
        LichHen,
        on_delete=models.PROTECT,
        related_name='benh_an',
        db_column='MaLichHen'
    )

    ngay_kham = models.DateField(
        db_column='NgayKham'
    )

    trieu_chung = models.TextField(
        db_column='TrieuChung'
    )

    chan_doan = models.TextField(
        db_column='ChanDoan'
    )

    class Meta:
        db_table = 'BENH_AN'
        verbose_name = 'Bệnh án'
        verbose_name_plural = 'Bệnh án'

    def __str__(self):
        return f"Bệnh án {self.ma_benh_an}"


class DonThuoc(models.Model):

    ma_don_thuoc = models.BigAutoField(
        primary_key=True,
        db_column='MaDonThuoc'
    )

    benh_an = models.ForeignKey(
        BenhAn,
        on_delete=models.PROTECT,
        related_name='don_thuocs',
        db_column='MaBenhAn'
    )

    thuoc = models.ForeignKey(
        Thuoc,
        on_delete=models.PROTECT,
        related_name='don_thuocs',
        db_column='MaThuoc'
    )

    so_luong = models.PositiveIntegerField(
        db_column='SoLuong'
    )

    # Lưu đơn giá thuốc tại thời điểm kê đơn.
    don_gia_ap_dung = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGiaApDung'
    )

    huong_dan_su_dung = models.TextField(
        db_column='HuongDanSuDung'
    )

    class Meta:
        db_table = 'DON_THUOC'
        verbose_name = 'Đơn thuốc'
        verbose_name_plural = 'Đơn thuốc'

        constraints = [
            models.UniqueConstraint(
                fields=['benh_an', 'thuoc'],
                name='unique_thuoc_trong_benh_an'
            )
        ]

    def __str__(self):
        return f"{self.thuoc} - {self.so_luong}"


class ChiTietDichVu(models.Model):

    ma_chi_tiet_dich_vu = models.BigAutoField(
        primary_key=True,
        db_column='MaChiTietDichVu'
    )

    benh_an = models.ForeignKey(
        BenhAn,
        on_delete=models.PROTECT,
        related_name='chi_tiet_dich_vus',
        db_column='MaBenhAn'
    )

    dich_vu = models.ForeignKey(
        DichVu,
        on_delete=models.PROTECT,
        related_name='chi_tiet_dich_vus',
        db_column='MaDichVu'
    )

    so_luong = models.PositiveIntegerField(
        db_column='SoLuong'
    )

    don_gia_ap_dung = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        db_column='DonGiaApDung'
    )

    class Meta:
        db_table = 'CHI_TIET_DICH_VU'
        verbose_name = 'Chi tiết dịch vụ'
        verbose_name_plural = 'Chi tiết dịch vụ'

        constraints = [
            models.UniqueConstraint(
                fields=['benh_an', 'dich_vu'],
                name='unique_dich_vu_trong_benh_an'
            )
        ]

    def __str__(self):
        return f"{self.dich_vu} - {self.so_luong}"
