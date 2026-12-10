from django.db import models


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

    han_su_dung = models.DateField(
        db_column='HanSuDung'
    )

    class Meta:
        db_table = 'THUOC'
        verbose_name = 'Thuốc'
        verbose_name_plural = 'Thuốc'

    def __str__(self):
        return self.ten_thuoc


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

    def __str__(self):
        return self.ten_dich_vu