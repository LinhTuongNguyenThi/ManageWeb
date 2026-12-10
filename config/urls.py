
from django.contrib import admin
from django.urls import path, include

from . import views


urlpatterns = [
    path('admin/', admin.site.urls),

    path('', views.home_view, name='home'),

    path('dashboard/', views.dashboard_view, name='dashboard'),

    path('accounts/', include('accounts.urls')),

    path('pets/', include('pets.urls')),

    path('appointments/', include('appointments.urls')),

    path('archive/', include('archive.urls')),
    
    path('medical/', include('medical.urls')),
]
