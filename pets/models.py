from django.db import models
from accounts.models import Profile
from django.db.models import Q
from django.db.models.functions import Lower, Trim

class ChuNuoi(models.Model):

    ma_chu_nuoi = models.BigAutoField(
        primary_key=True,
        db_column='MaChuNuoi'
    )

    profile = models.OneToOneField(
        Profile,
        on_delete=models.PROTECT,
        related_name='chu_nuoi',
        db_column='MaProfile',
        blank=True,
        null=True
    )

    is_archived = models.BooleanField(
        default=False,
        verbose_name='Đã lưu trữ'
    )

    archived_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Thời điểm lưu trữ'
    )    


    ho_ten = models.CharField(
        max_length=100,
        db_column='HoTen'
    )

    so_dien_thoai = models.CharField(
        max_length=15,
        db_column='SoDienThoai',
        unique=True
    )

    email = models.EmailField(
        max_length=254,
        db_column='Email',
        blank=True,
        null=True
    )

    dia_chi = models.CharField(
        max_length=255,
        db_column='DiaChi'
    )

    class Meta:
        db_table = 'CHU_NUOI'
        verbose_name = 'Chủ nuôi'
        verbose_name_plural = 'Chủ nuôi'

        constraints = [
            models.UniqueConstraint(
                Lower(Trim('email')),
                condition=Q(email__isnull=False) & ~Q(email=''),
                name='uq_chunuoi_email_ci'
            )
        ]

    def __str__(self):
        return self.ho_ten


class ThuCung(models.Model):

    ma_thu_cung = models.BigAutoField(
        primary_key=True,
        db_column='MaThuCung'
    )

    chu_nuoi = models.ForeignKey(
        ChuNuoi,
        on_delete=models.PROTECT,
        related_name='thu_cungs',
        db_column='MaChuNuoi'
    )

    is_archived = models.BooleanField(
        default=False,
        verbose_name='Đã lưu trữ'
    )

    archived_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Thời điểm lưu trữ'
    )

    ten_thu_cung = models.CharField(
        max_length=100,
        db_column='TenThuCung'
    )

    loai = models.CharField(
        max_length=50,
        db_column='Loai'
    )

    giong = models.CharField(
        max_length=100,
        db_column='Giong',
        blank=True,
        null=True
    )

    ngay_sinh = models.DateField(
        db_column='NgaySinh',
        blank=True,
        null=True
    )

    gioi_tinh = models.CharField(
        max_length=10,
        db_column='GioiTinh'
    )

    class Meta:
        db_table = 'THU_CUNG'
        verbose_name = 'Thú cưng'
        verbose_name_plural = 'Thú cưng'

    def __str__(self):
        return self.ten_thu_cung