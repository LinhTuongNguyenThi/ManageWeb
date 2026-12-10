from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm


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