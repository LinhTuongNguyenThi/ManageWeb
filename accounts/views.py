from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test

from .forms import RegisterForm
from django.contrib.auth import logout

def register_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()

            login(request, user)

            messages.success(
                request,
                'Đăng ký tài khoản thành công!'
            )

            return redirect('home')

    else:
        form = RegisterForm()

    return render(
        request,
        'accounts/register.html',
        {'form': form}
    )


def login_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            messages.success(
                request,
                'Đăng nhập thành công!'
            )

            return redirect('dashboard')

    else:
        form = AuthenticationForm()

    form.fields['username'].widget.attrs.update({
        'placeholder': 'Tên đăng nhập',
        'autocomplete': 'username',
    })

    form.fields['password'].widget.attrs.update({
        'placeholder': 'Mật khẩu',
        'autocomplete': 'current-password',
    })

    return render(
        request,
        'accounts/login.html',
        {'form': form}
    )

def logout_view(request):

    if request.method == 'POST':
        logout(request)
        messages.success(request, 'Đăng xuất thành công!')
        return redirect('home')

    return redirect('home')


def is_admin(user):
    return (
        user.is_authenticated
        and hasattr(user, 'profile')
        and user.profile.role == 'ADMIN'
    )


@login_required(login_url='accounts:login')
@user_passes_test(is_admin, login_url='accounts:login')
def user_list_view(request):
    users = User.objects.select_related('profile').order_by('id')

    return render(request, 'accounts/user_list.html', {
        'users': users
    })