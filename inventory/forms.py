
from django import forms
from decimal import Decimal

from .models import Thuoc, DichVu


class ThuocForm(forms.ModelForm):

    class Meta:
        model = Thuoc

        fields = [
            'ten_thuoc',
            'don_vi_tinh',
            'don_gia',
            'so_luong_ton',
            'han_su_dung',
        ]

        labels = {
            'ten_thuoc': 'Tên thuốc',
            'don_vi_tinh': 'Đơn vị tính',
            'don_gia': 'Đơn giá',
            'so_luong_ton': 'Số lượng tồn',
            'han_su_dung': 'Hạn sử dụng',
        }

        widgets = {
            'ten_thuoc': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nhập tên thuốc',
            }),

            'don_vi_tinh': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ví dụ: Viên, Chai, Hộp',
            }),

            'don_gia': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '0.01',
                'placeholder': 'Nhập đơn giá',
            }),

            'so_luong_ton': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '1',
                'placeholder': 'Nhập số lượng tồn',
            }),

            'han_su_dung': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

    def clean_don_gia(self):
        don_gia = self.cleaned_data['don_gia']

        if don_gia < Decimal('0'):
            raise forms.ValidationError(
                'Đơn giá không được nhỏ hơn 0.'
            )

        return don_gia


class DichVuForm(forms.ModelForm):

    class Meta:
        model = DichVu

        fields = [
            'ten_dich_vu',
            'don_gia',
            'mo_ta',
            'loai_dich_vu',
        ]

        labels = {
            'ten_dich_vu': 'Tên dịch vụ',
            'don_gia': 'Đơn giá',
            'mo_ta': 'Mô tả',
            'loai_dich_vu': 'Loại dịch vụ',
        }

        widgets = {
            'ten_dich_vu': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nhập tên dịch vụ',
            }),

            'don_gia': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0',
                'step': '0.01',
                'placeholder': 'Nhập đơn giá',
            }),

            'mo_ta': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Nhập mô tả dịch vụ',
            }),

            'loai_dich_vu': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ví dụ: Khám bệnh, Tiêm phòng',
            }),
        }

    def clean_don_gia(self):
        don_gia = self.cleaned_data['don_gia']

        if don_gia < Decimal('0'):
            raise forms.ValidationError(
                'Đơn giá không được nhỏ hơn 0.'
            )

        return don_gia
