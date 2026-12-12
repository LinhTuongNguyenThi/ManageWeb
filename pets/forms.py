
from django import forms
from .models import ChuNuoi, ThuCung


# =====================================================
# FORM THÔNG TIN CHỦ NUÔI / KHÁCH HÀNG
# =====================================================

class OwnerForm(forms.ModelForm):

    class Meta:
        model = ChuNuoi

        fields = [
            'ho_ten',
            'so_dien_thoai',
            'email',
            'dia_chi',
        ]

        labels = {
            'ho_ten': 'Họ và tên',
            'so_dien_thoai': 'Số điện thoại',
            'email': 'Email',
            'dia_chi': 'Địa chỉ',
        }

        widgets = {
            'ho_ten': forms.TextInput(attrs={
                'placeholder': 'Nhập họ và tên',
            }),

            'so_dien_thoai': forms.TextInput(attrs={
                'placeholder': 'Nhập số điện thoại',
            }),

            'email': forms.EmailInput(attrs={
                'placeholder': 'Nhập địa chỉ email',
            }),

            'dia_chi': forms.TextInput(attrs={
                'placeholder': 'Nhập địa chỉ',
            }),
        }

    # -------------------------------------------------
    # KIỂM TRA SỐ ĐIỆN THOẠI
    # -------------------------------------------------

    def clean_so_dien_thoai(self):

        so_dien_thoai = self.cleaned_data.get(
            'so_dien_thoai', ''
        ).strip()

        if not so_dien_thoai:
            raise forms.ValidationError(
                'Vui lòng nhập số điện thoại.'
            )

        queryset = ChuNuoi.objects.filter(
            so_dien_thoai=so_dien_thoai
        )

        # Không kiểm tra trùng với chính hồ sơ đang sửa
        if self.instance.pk:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise forms.ValidationError(
                'Số điện thoại này đã được sử dụng trong hồ sơ khác.'
            )

        return so_dien_thoai

    # -------------------------------------------------
    # KIỂM TRA EMAIL
    # -------------------------------------------------

    def clean_email(self):

        email = self.cleaned_data.get('email')

        if not email:
            return None

        email = email.strip().lower()

        queryset = ChuNuoi.objects.filter(
            email__iexact=email
        )

        # Không kiểm tra trùng với chính hồ sơ đang sửa
        if self.instance.pk:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng trong hồ sơ khác.'
            )

        return email


# =====================================================
# FORM THÔNG TIN THÚ CƯNG
# =====================================================

class ThuCungForm(forms.ModelForm):

    gioi_tinh = forms.ChoiceField(
        choices=[
            ('Đực', 'Đực'),
            ('Cái', 'Cái'),
            ('Khác', 'Khác'),
        ],
        label='Giới tính',
    )

    class Meta:
        model = ThuCung

        fields = [
            'ten_thu_cung',
            'loai',
            'giong',
            'ngay_sinh',
            'gioi_tinh',
        ]

        labels = {
            'ten_thu_cung': 'Tên thú cưng',
            'loai': 'Loài',
            'giong': 'Giống',
            'ngay_sinh': 'Ngày sinh',
        }

        widgets = {
            'ten_thu_cung': forms.TextInput(attrs={
                'placeholder': 'Nhập tên thú cưng',
            }),

            'loai': forms.TextInput(attrs={
                'placeholder': 'Ví dụ: Chó, Mèo',
            }),

            'giong': forms.TextInput(attrs={
                'placeholder': 'Ví dụ: Poodle, Corgi',
            }),

            'ngay_sinh': forms.DateInput(attrs={
                'type': 'date',
            }),
        }
