
from decimal import Decimal, InvalidOperation

from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory, BaseInlineFormSet

from .models import (
    Thuoc,
    DichVu,
    PhieuNhap,
    LoThuoc,
    ChiTietPhieuNhap,
)


# =====================================================
# 1. WIDGET VÀ FIELD NHẬP TIỀN VIỆT NAM
# =====================================================

class VNDInput(forms.TextInput):

    def __init__(self, attrs=None):
        default_attrs = {
            'class': 'form-control',
            'inputmode': 'decimal',
            'placeholder': 'Ví dụ: 5.000.000',
        }

        if attrs:
            default_attrs.update(attrs)

        super().__init__(default_attrs)

    def format_value(self, value):

        if value in (None, ''):
            return ''

        try:
            number = Decimal(str(value))

            formatted = f'{number:,.2f}'

            # Dấu phẩy phân cách hàng nghìn thành dấu chấm.
            # Dấu chấm thập phân thành dấu phẩy.
            formatted = (
                formatted
                .replace(',', '_')
                .replace('.', ',')
                .replace('_', '.')
            )

            # Bỏ phần thập phân nếu bằng 0.
            if formatted.endswith(',00'):
                formatted = formatted[:-3]

            return formatted

        except (ValueError, TypeError, InvalidOperation):
            return value


class VNDDecimalField(forms.DecimalField):

    widget = VNDInput

    def to_python(self, value):

        if isinstance(value, str):

            value = value.strip().replace(' ', '')

            if not value:
                return None

            # Trường hợp nhập theo định dạng Việt Nam:
            # 5.000.000,50 -> 5000000.50
            if '.' in value and ',' in value:

                value = (
                    value
                    .replace('.', '')
                    .replace(',', '.')
                )

            # Trường hợp chỉ có dấu phẩy:
            # 5000,50 -> 5000.50
            elif ',' in value:

                value = value.replace(',', '.')

            # Trường hợp chỉ có dấu chấm:
            # 5.000.000 -> 5000000
            # Quy ước dấu chấm là dấu phân cách hàng nghìn.

            elif '.' in value:

                value = value.replace('.', '')

        return super().to_python(value)


# =====================================================
# 2. FORM THUỐC
# =====================================================

class ThuocForm(forms.ModelForm):

    don_gia = VNDDecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        label='Đơn giá (VNĐ)',
        required=True,
    )

    class Meta:
        model = Thuoc

        fields = [
            'ten_thuoc',
            'don_vi_tinh',
            'don_gia',
            'han_su_dung',
        ]

        labels = {
            'ten_thuoc': 'Tên thuốc',
            'don_vi_tinh': 'Đơn vị tính',
            'don_gia': 'Đơn giá (VNĐ)',
            'han_su_dung': 'Hạn sử dụng',
        }

        widgets = {
            'ten_thuoc': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ví dụ: Vitamin tổng hợp cho chó',
            }),

            'don_vi_tinh': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ví dụ: Viên, Hộp, Chai, Lọ',
            }),

            'han_su_dung': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

        help_texts = {
            'han_su_dung': (
                'Trường tương thích với dữ liệu cũ. '
                'Hạn sử dụng thực tế được quản lý theo từng lô thuốc.'
            ),
        }

    def clean_don_gia(self):

        don_gia = self.cleaned_data.get('don_gia')

        if don_gia is None or don_gia < 0:
            raise ValidationError(
                'Đơn giá không được âm.'
            )

        return don_gia

    def save(self, commit=True):

        instance = super().save(commit=False)

        # Thuốc mới bắt đầu với tồn kho bằng 0.
        # Tồn kho chỉ tăng khi xác nhận phiếu nhập.
        if self.instance._state.adding:
            instance.so_luong_ton = 0

        if commit:
            instance.save()
            self.save_m2m()

        return instance


# =====================================================
# 3. FORM DỊCH VỤ
# =====================================================

class DichVuForm(forms.ModelForm):

    don_gia = VNDDecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        label='Đơn giá (VNĐ)',
        required=True,
    )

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
            'don_gia': 'Đơn giá (VNĐ)',
            'mo_ta': 'Mô tả dịch vụ',
            'loai_dich_vu': 'Loại dịch vụ',
        }

        widgets = {
            'ten_dich_vu': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nhập tên dịch vụ...',
            }),

            'mo_ta': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Nhập mô tả chi tiết dịch vụ...',
                'rows': 4,
            }),

            'loai_dich_vu': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': (
                    'Ví dụ: Khám bệnh, Tiêm phòng, Xét nghiệm...'
                ),
            }),
        }

    def clean_don_gia(self):

        don_gia = self.cleaned_data.get('don_gia')

        if don_gia is None or don_gia < 0:
            raise ValidationError(
                'Đơn giá dịch vụ không được âm.'
            )

        return don_gia


# =====================================================
# 4. FORM PHIẾU NHẬP
# =====================================================

class PhieuNhapForm(forms.ModelForm):

    class Meta:
        model = PhieuNhap

        fields = [
            'ghi_chu',
        ]

        labels = {
            'ghi_chu': 'Ghi chú phiếu nhập',
        }

        widgets = {
            'ghi_chu': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ghi chú phiếu nhập (nếu có)',
            }),
        }


# =====================================================
# 5. FORM LÔ THUỐC
# =====================================================

class LoThuocForm(forms.ModelForm):

    class Meta:
        model = LoThuoc

        fields = [
            'thuoc',
            'so_lo',
            'ngay_san_xuat',
            'han_su_dung',
        ]

        labels = {
            'thuoc': 'Tên thuốc',
            'so_lo': 'Số lô',
            'ngay_san_xuat': 'Ngày sản xuất',
            'han_su_dung': 'Hạn sử dụng',
        }

        widgets = {
            'thuoc': forms.Select(attrs={
                'class': 'form-control',
            }),

            'so_lo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nhập số lô thuốc',
            }),

            'ngay_san_xuat': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'han_su_dung': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
        }

    def clean(self):

        cleaned_data = super().clean()

        ngay_san_xuat = cleaned_data.get('ngay_san_xuat')
        han_su_dung = cleaned_data.get('han_su_dung')

        if (
            ngay_san_xuat
            and han_su_dung
            and ngay_san_xuat > han_su_dung
        ):
            raise ValidationError(
                'Ngày sản xuất không được sau hạn sử dụng.'
            )

        return cleaned_data


# =====================================================
# 6. FORM CHI TIẾT PHIẾU NHẬP
# =====================================================

class ChiTietPhieuNhapForm(forms.ModelForm):

    don_gia_nhap = VNDDecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        label='Đơn giá nhập (VNĐ)',
        required=True,
    )

    class Meta:
        model = ChiTietPhieuNhap

        fields = [
            'lo_thuoc',
            'so_luong_nhap',
            'don_gia_nhap',
        ]

        labels = {
            'lo_thuoc': 'Lô thuốc',
            'so_luong_nhap': 'Số lượng nhập',
            'don_gia_nhap': 'Đơn giá nhập (VNĐ)',
        }

        widgets = {
            'lo_thuoc': forms.Select(attrs={
                'class': 'form-control',
            }),

            'so_luong_nhap': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '1',
                'step': '1',
            }),
        }

    def clean_so_luong_nhap(self):

        so_luong = self.cleaned_data.get('so_luong_nhap')

        if so_luong is None or so_luong <= 0:
            raise ValidationError(
                'Số lượng nhập phải lớn hơn 0.'
            )

        return so_luong

    def clean_don_gia_nhap(self):

        don_gia = self.cleaned_data.get('don_gia_nhap')

        if don_gia is None or don_gia < 0:
            raise ValidationError(
                'Đơn giá nhập không được âm.'
            )

        return don_gia


# =====================================================
# 7. FORMSET CHI TIẾT PHIẾU NHẬP
# =====================================================

class BaseChiTietPhieuNhapFormSet(BaseInlineFormSet):

    def clean(self):

        super().clean()

        # Không kiểm tra trùng lặp nếu có dòng dữ liệu lỗi.
        if any(self.errors):
            return

        # Phiếu đã xác nhận hoặc đã hủy không được sửa chi tiết.
        if (
            self.instance.pk
            and self.instance.trang_thai != 'NHAP'
        ):
            raise ValidationError(
                'Chỉ được chỉnh sửa chi tiết khi phiếu '
                'đang ở trạng thái lập.'
            )

        cac_lo_thuoc = set()
        so_dong_hop_le = 0

        for form in self.forms:

            if not form.cleaned_data:
                continue

            if form.cleaned_data.get('DELETE'):
                continue

            lo_thuoc = form.cleaned_data.get('lo_thuoc')

            # Bỏ qua dòng trống.
            if not lo_thuoc:
                continue

            so_dong_hop_le += 1

            if lo_thuoc.pk in cac_lo_thuoc:
                raise ValidationError(
                    'Một lô thuốc không được xuất hiện hai lần '
                    'trong cùng một phiếu nhập.'
                )

            cac_lo_thuoc.add(lo_thuoc.pk)

        if so_dong_hop_le == 0:
            raise ValidationError(
                'Phiếu nhập phải có ít nhất một dòng thuốc hợp lệ.'
            )


ChiTietPhieuNhapFormSet = inlineformset_factory(
    PhieuNhap,
    ChiTietPhieuNhap,
    form=ChiTietPhieuNhapForm,
    formset=BaseChiTietPhieuNhapFormSet,
    extra=1,
    can_delete=True,
)
