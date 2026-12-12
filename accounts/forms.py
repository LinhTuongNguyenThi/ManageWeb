from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import BacSi, LeTan


class RegisterForm(UserCreationForm):

    first_name = forms.CharField(
        max_length=150,
        required=True,
        label='Họ và tên',
        widget=forms.TextInput(attrs={
            'placeholder': 'Họ và tên',
            'autocomplete': 'name',
        })
    )

    email = forms.EmailField(
        required=True,
        label='Email',
        widget=forms.EmailInput(attrs={
            'placeholder': 'Địa chỉ email',
            'autocomplete': 'email',
        })
    )

    phone = forms.CharField(
        max_length=15,
        required=True,
        label='Số điện thoại',
        widget=forms.TextInput(attrs={
            'placeholder': 'Số điện thoại',
            'autocomplete': 'tel',
        })
    )

    dia_chi = forms.CharField(
        max_length=255,
        required=True,
        label='Địa chỉ',
        widget=forms.TextInput(attrs={
            'placeholder': 'Địa chỉ của bạn',
            'autocomplete': 'street-address',
        })
    )

    password1 = forms.CharField(
        label='Mật khẩu',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Mật khẩu',
            'autocomplete': 'new-password',
        })
    )

    password2 = forms.CharField(
        label='Xác nhận mật khẩu',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Xác nhận mật khẩu',
            'autocomplete': 'new-password',
        })
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['accept_terms'] = forms.BooleanField(
            required=True,
            label='Tôi đồng ý với điều khoản và chính sách'
        )

    class Meta:
        model = User

        fields = [
            'first_name',
            'email',
            'username',
            'password1',
            'password2',
        ]

        labels = {
            'username': 'Tên đăng nhập',
        }

        help_texts = {
            'username': '',
        }

        widgets = {
            'username': forms.TextInput(attrs={
                'placeholder': 'Tên đăng nhập',
                'autocomplete': 'username',
            }),
        }

    def clean_email(self):
        email = self.cleaned_data['email']

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng.'
            )

        return email


class DoctorCreateForm(forms.Form):

    # Thông tin tài khoản đăng nhập
    username = forms.CharField(
        max_length=150,
        label='Tên đăng nhập',
        widget=forms.TextInput(attrs={
            'placeholder': 'Tên đăng nhập',
        })
    )

    password1 = forms.CharField(
        label='Mật khẩu',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Mật khẩu',
        })
    )

    password2 = forms.CharField(
        label='Xác nhận mật khẩu',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Nhập lại mật khẩu',
        })
    )

    # Thông tin bác sĩ
    ho_ten = forms.CharField(
        max_length=100,
        label='Họ và tên',
        widget=forms.TextInput(attrs={
            'placeholder': 'Họ và tên bác sĩ',
        })
    )

    so_dien_thoai = forms.CharField(
        max_length=15,
        label='Số điện thoại',
        widget=forms.TextInput(attrs={
            'placeholder': 'Số điện thoại',
        })
    )

    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'placeholder': 'Địa chỉ email',
        })
    )

    chuyen_khoa = forms.CharField(
        max_length=100,
        label='Chuyên khoa',
        widget=forms.TextInput(attrs={
            'placeholder': 'Ví dụ: Thú y ngoại khoa',
        })
    )

    bang_cap = forms.CharField(
        max_length=150,
        label='Bằng cấp',
        widget=forms.TextInput(attrs={
            'placeholder': 'Thông tin bằng cấp',
        })
    )

    def clean_username(self):
        username = self.cleaned_data['username']

        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                'Tên đăng nhập này đã được sử dụng.'
            )

        return username

    def clean_email(self):
        email = self.cleaned_data['email']

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng.'
            )

        return email

    def clean_so_dien_thoai(self):
        so_dien_thoai = self.cleaned_data['so_dien_thoai']

        if BacSi.objects.filter(
            so_dien_thoai=so_dien_thoai
        ).exists():
            raise forms.ValidationError(
                'Số điện thoại này đã được sử dụng.'
            )

        return so_dien_thoai

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            self.add_error(
                'password2',
                'Mật khẩu xác nhận không khớp.'
            )

        return cleaned_data



class DoctorUpdateForm(forms.ModelForm):

    class Meta:
        model = BacSi
        fields = [
            'ho_ten',
            'so_dien_thoai',
            'email',
            'chuyen_khoa',
            'bang_cap',
        ]

        labels = {
            'ho_ten': 'Họ và tên',
            'so_dien_thoai': 'Số điện thoại',
            'email': 'Email',
            'chuyen_khoa': 'Chuyên khoa',
            'bang_cap': 'Bằng cấp',
        }

        widgets = {
            'ho_ten': forms.TextInput(attrs={
                'placeholder': 'Họ và tên bác sĩ',
            }),
            'so_dien_thoai': forms.TextInput(attrs={
                'placeholder': 'Số điện thoại',
            }),
            'email': forms.EmailInput(attrs={
                'placeholder': 'Địa chỉ email',
            }),
            'chuyen_khoa': forms.TextInput(attrs={
                'placeholder': 'Chuyên khoa',
            }),
            'bang_cap': forms.TextInput(attrs={
                'placeholder': 'Thông tin bằng cấp',
            }),
        }

    def clean_email(self):
        email = self.cleaned_data['email']

        user = self.instance.profile.user

        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=user.pk).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng.'
            )

        if BacSi.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng cho bác sĩ khác.'
            )

        return email

    def clean_so_dien_thoai(self):
        so_dien_thoai = self.cleaned_data['so_dien_thoai']

        if BacSi.objects.filter(
            so_dien_thoai=so_dien_thoai
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Số điện thoại này đã được sử dụng.'
            )

        return so_dien_thoai


class ReceptionistCreateForm(forms.Form):

    username = forms.CharField(
        max_length=150,
        label='Tên đăng nhập'
    )

    password1 = forms.CharField(
        label='Mật khẩu',
        widget=forms.PasswordInput()
    )

    password2 = forms.CharField(
        label='Xác nhận mật khẩu',
        widget=forms.PasswordInput()
    )

    ho_ten = forms.CharField(
        max_length=100,
        label='Họ và tên'
    )

    so_dien_thoai = forms.CharField(
        max_length=15,
        label='Số điện thoại'
    )

    email = forms.EmailField(
        label='Email'
    )

    ca_truc = forms.CharField(
        max_length=100,
        label='Ca trực'
    )

    def clean_username(self):
        username = self.cleaned_data['username']

        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                'Tên đăng nhập này đã được sử dụng.'
            )

        return username

    def clean_email(self):
        email = self.cleaned_data['email']

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng.'
            )

        if LeTan.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng cho lễ tân khác.'
            )

        return email

    def clean_so_dien_thoai(self):
        so_dien_thoai = self.cleaned_data['so_dien_thoai']

        if LeTan.objects.filter(so_dien_thoai=so_dien_thoai).exists():
            raise forms.ValidationError(
                'Số điện thoại này đã được sử dụng.'
            )

        return so_dien_thoai

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            self.add_error(
                'password2',
                'Mật khẩu xác nhận không khớp.'
            )

        return cleaned_data



class ReceptionistUpdateForm(forms.ModelForm):

    class Meta:
        model = LeTan

        fields = [
            'ho_ten',
            'so_dien_thoai',
            'email',
            'ca_truc',
        ]

        labels = {
            'ho_ten': 'Họ và tên',
            'so_dien_thoai': 'Số điện thoại',
            'email': 'Email',
            'ca_truc': 'Ca trực',
        }

        widgets = {
            'ho_ten': forms.TextInput(attrs={
                'placeholder': 'Họ và tên lễ tân',
            }),
            'so_dien_thoai': forms.TextInput(attrs={
                'placeholder': 'Số điện thoại',
            }),
            'email': forms.EmailInput(attrs={
                'placeholder': 'Địa chỉ email',
            }),
            'ca_truc': forms.TextInput(attrs={
                'placeholder': 'Ví dụ: Ca sáng',
            }),
        }

    def clean_email(self):
        email = self.cleaned_data['email']
        user = self.instance.profile.user

        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=user.pk).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng.'
            )

        if LeTan.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Email này đã được sử dụng cho lễ tân khác.'
            )

        return email

    def clean_so_dien_thoai(self):
        so_dien_thoai = self.cleaned_data['so_dien_thoai']

        if LeTan.objects.filter(
            so_dien_thoai=so_dien_thoai
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'Số điện thoại này đã được sử dụng.'
            )

        return so_dien_thoai