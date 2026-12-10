
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Profile(models.Model):

    ROLE_CHOICES = [
        ('ADMIN', 'Quản trị viên'),
        ('RECEPTIONIST', 'Lễ tân'),
        ('DOCTOR', 'Bác sĩ'),
        ('CUSTOMER', 'Khách hàng'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='CUSTOMER'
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

    was_active_before_archive = models.BooleanField(
        default=True,
        verbose_name='Tài khoản hoạt động trước khi lưu trữ'
    )   

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"


class BacSi(models.Model):

    ma_bac_si = models.BigAutoField(
        primary_key=True,
        db_column='MaBacSi'
    )

    profile = models.OneToOneField(
        Profile,
        on_delete=models.PROTECT,
        related_name='bac_si'
    )

    ho_ten = models.CharField(
        max_length=100,
        db_column='HoTen'
    )

    so_dien_thoai = models.CharField(
        max_length=15,
        db_column='SoDienThoai'
    )

    email = models.EmailField(
        max_length=254,
        db_column='Email'
    )

    chuyen_khoa = models.CharField(
        max_length=100,
        db_column='ChuyenKhoa'
    )

    bang_cap = models.CharField(
        max_length=150,
        db_column='BangCap'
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

    was_active_before_archive = models.BooleanField(
        default=True,
        verbose_name='Tài khoản hoạt động trước khi lưu trữ'
    )    

    class Meta:
        db_table = 'BAC_SI'
        verbose_name = 'Bác sĩ'
        verbose_name_plural = 'Bác sĩ'

    def __str__(self):
        return self.ho_ten


class LeTan(models.Model):

    ma_le_tan = models.BigAutoField(
        primary_key=True,
        db_column='MaLeTan'
    )

    profile = models.OneToOneField(
        Profile,
        on_delete=models.PROTECT,
        related_name='le_tan'
    )

    ho_ten = models.CharField(
        max_length=100,
        db_column='HoTen'
    )

    so_dien_thoai = models.CharField(
        max_length=15,
        db_column='SoDienThoai'
    )

    email = models.EmailField(
        max_length=254,
        db_column='Email'
    )

    ca_truc = models.CharField(
        max_length=100,
        db_column='CaTruc'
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

    was_active_before_archive = models.BooleanField(
        default=True,
        verbose_name='Tài khoản hoạt động trước khi lưu trữ'
    )    

    was_active_before_archive = models.BooleanField(
        default=True,
        verbose_name='Tài khoản hoạt động trước khi lưu trữ'
    )    

    class Meta:
        db_table = 'LE_TAN'
        verbose_name = 'Lễ tân'
        verbose_name_plural = 'Lễ tân'

    def __str__(self):
        return self.ho_ten
