from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required

from accounts.models import Profile


def home_view(request):
    context = {
        'profile': None,
        'role': None,
    }

    if request.user.is_authenticated:
        profile, created = Profile.objects.get_or_create(
            user=request.user,
            defaults={'role': 'CUSTOMER'}
        )

        role = 'ADMIN' if request.user.is_superuser else profile.role

        context.update({
            'profile': profile,
            'role': role,
        })

    return render(request, 'home.html', context)


@login_required(login_url='accounts:login')
def dashboard_view(request):
    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'CUSTOMER'}
    )

    role = 'ADMIN' if request.user.is_superuser else profile.role

    context = {
        'profile': profile,
        'role': role,
    }

    return render(request, 'dashboard.html', context)