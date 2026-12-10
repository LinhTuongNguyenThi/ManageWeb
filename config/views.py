from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required

from accounts.models import Profile


def home_view(request):
    return render(request, 'home.html')


@login_required(login_url='accounts:login')
def dashboard_view(request):

    profile, created = Profile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'CUSTOMER'}
    )

    return render(
        request,
        'dashboard.html',
        {
            'profile': profile,
        }
    )