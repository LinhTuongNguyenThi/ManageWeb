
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

    class Meta:
        db_table = 'LE_TAN'
        verbose_name = 'Lễ tân'
        verbose_name_plural = 'Lễ tân'

    def __str__(self):
        return self.ho_ten



class OTPChallenge(models.Model):

    first_name = models.CharField(
        max_length=150,
        verbose_name='Họ và tên'
    )

    email = models.EmailField(
        max_length=254,
        verbose_name='Email'
    )

    phone = models.CharField(
        max_length=15,
        verbose_name='Số điện thoại'
    )

    dia_chi = models.CharField(
        max_length=255,
        verbose_name='Địa chỉ'
    )


    username = models.CharField(
        max_length=150,
        verbose_name='Tên đăng nhập'
    )

    password_hash = models.CharField(
        max_length=256,
        verbose_name='Mật khẩu đã mã hóa'
    )

    otp_hash = models.CharField(
        max_length=128,
        verbose_name='OTP đã mã hóa'
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Thời điểm tạo'
    )

    expires_at = models.DateTimeField(
        verbose_name='Thời điểm hết hạn'
    )

    attempts = models.PositiveSmallIntegerField(
        default=0,
        verbose_name='Số lần nhập sai'
    )

    is_used = models.BooleanField(
        default=False,
        verbose_name='Đã sử dụng'
    )

    class Meta:
        verbose_name = 'Yêu cầu xác minh OTP'
        verbose_name_plural = 'Yêu cầu xác minh OTP'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.email} - {self.created_at}"
