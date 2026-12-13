
from django import forms
from django.utils import timezone
from django.core.exceptions import ObjectDoesNotExist

from .models import LichHen
from pets.models import ThuCung
from accounts.models import BacSi


class LichHenForm(forms.ModelForm):

    class Meta:
        model = LichHen
        fields = [
            'thu_cung',
            'ngay_gio_hen',
            'ly_do_kham',
        ]

        labels = {
            'thu_cung': 'Thú cưng',
            'ngay_gio_hen': 'Ngày giờ hẹn',
            'ly_do_kham': 'Lý do khám',
        }

        widgets = {
            'thu_cung': forms.Select(
                attrs={'class': 'form-control'}
            ),
            'ngay_gio_hen': forms.DateTimeInput(
                attrs={
                    'class': 'form-control',
                    'type': 'datetime-local',
                },
                format='%Y-%m-%dT%H:%M',
            ),
            'ly_do_kham': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Nhập lý do khám...',
                }
            ),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        pets = ThuCung.objects.filter(
            is_archived=False,
            chu_nuoi__is_archived=False,
            chu_nuoi__profile__is_archived=False,
            chu_nuoi__profile__user__is_active=True,
        ).select_related('chu_nuoi')

        if user and not user.is_superuser:
            try:
                role = user.profile.role
            except ObjectDoesNotExist:
                role = ''

            if role == 'CUSTOMER':
                pets = pets.filter(
                    chu_nuoi__profile__user=user
                )

        self.fields['thu_cung'].queryset = pets
        self.fields['ngay_gio_hen'].input_formats = [
            '%Y-%m-%dT%H:%M'
        ]

    def clean_ngay_gio_hen(self):
        ngay_gio = self.cleaned_data['ngay_gio_hen']

        if ngay_gio <= timezone.now():
            raise forms.ValidationError(
                'Ngày giờ hẹn phải nằm trong tương lai.'
            )

        return ngay_gio


class LichHenDuyetForm(forms.ModelForm):

    class Meta:
        model = LichHen
        fields = ['bac_si', 'trang_thai']

        labels = {
            'bac_si': 'Bác sĩ phụ trách',
            'trang_thai': 'Trạng thái lịch hẹn',
        }

        widgets = {
            'bac_si': forms.Select(
                attrs={'class': 'form-control'}
            ),
            'trang_thai': forms.Select(
                attrs={'class': 'form-control'}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['bac_si'].queryset = BacSi.objects.filter(
            is_archived=False,
            profile__is_archived=False,
            profile__user__is_active=True,
        ).select_related('profile', 'profile__user')

        self.fields['trang_thai'].choices = [
            ('CHO_XAC_NHAN', 'Chờ xác nhận'),
            ('DA_XAC_NHAN', 'Đã xác nhận'),
            ('HOAN_THANH', 'Hoàn thành'),
        ]

    def clean(self):
        cleaned_data = super().clean()

        bac_si = cleaned_data.get('bac_si')
        trang_thai = cleaned_data.get('trang_thai')

        if trang_thai in ['DA_XAC_NHAN', 'HOAN_THANH'] and not bac_si:
            self.add_error(
                'bac_si',
                'Cần phân công bác sĩ trước khi xác nhận lịch hẹn.'
            )

        if (
            trang_thai == 'HOAN_THANH'
            and self.instance.pk
            and self.instance.trang_thai != 'DA_XAC_NHAN'
        ):
            self.add_error(
                'trang_thai',
                'Chỉ lịch hẹn đã xác nhận mới được chuyển sang hoàn thành.'
            )

        return cleaned_data
