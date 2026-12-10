
from django import forms
from django.utils import timezone

from .models import BenhAn, DonThuoc, ChiTietDichVu
from inventory.models import Thuoc, DichVu


class BenhAnForm(forms.ModelForm):
    class Meta:
        model = BenhAn
        fields = [
            'ngay_kham',
            'trieu_chung',
            'chan_doan',
        ]

        labels = {
            'ngay_kham': 'Ngày khám',
            'trieu_chung': 'Triệu chứng',
            'chan_doan': 'Chẩn đoán',
        }

        widgets = {
            'ngay_kham': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'trieu_chung': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Mô tả triệu chứng của thú cưng...',
            }),
            'chan_doan': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Nhập kết quả chẩn đoán...',
            }),
        }


class DonThuocForm(forms.ModelForm):
    class Meta:
        model = DonThuoc
        fields = [
            'thuoc',
            'so_luong',
            'huong_dan_su_dung',
        ]

        labels = {
            'thuoc': 'Tên thuốc',
            'so_luong': 'Số lượng',
            'huong_dan_su_dung': 'Hướng dẫn sử dụng',
        }

        widgets = {
            'thuoc': forms.Select(attrs={
                'class': 'form-control',
            }),
            'so_luong': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
            }),
            'huong_dan_su_dung': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ví dụ: Uống sau bữa ăn...',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['thuoc'].queryset = Thuoc.objects.filter(
            so_luong_ton__gt=0,
            han_su_dung__gte=timezone.localdate(),
        ).order_by('ten_thuoc')

    def clean_so_luong(self):
        so_luong = self.cleaned_data['so_luong']
        thuoc = self.cleaned_data.get('thuoc')

        if so_luong < 1:
            raise forms.ValidationError(
                'Số lượng thuốc phải lớn hơn 0.'
            )

        if thuoc and so_luong > thuoc.so_luong_ton:
            raise forms.ValidationError(
                f'Kho chỉ còn {thuoc.so_luong_ton} '
                f'{thuoc.don_vi_tinh}.'
            )

        return so_luong


class ChiTietDichVuForm(forms.ModelForm):
    class Meta:
        model = ChiTietDichVu
        fields = [
            'dich_vu',
            'so_luong',
        ]

        labels = {
            'dich_vu': 'Dịch vụ',
            'so_luong': 'Số lượng',
        }

        widgets = {
            'dich_vu': forms.Select(attrs={
                'class': 'form-control',
            }),
            'so_luong': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['dich_vu'].queryset = DichVu.objects.order_by(
            'ten_dich_vu'
        )

    def clean_so_luong(self):
        so_luong = self.cleaned_data['so_luong']

        if so_luong < 1:
            raise forms.ValidationError(
                'Số lượng dịch vụ phải lớn hơn 0.'
            )

        return so_luong
