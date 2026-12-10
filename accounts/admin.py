from django.contrib import admin
from .models import Profile, BacSi, LeTan


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role')
    list_filter = ('role',)
    search_fields = ('user__username',)


@admin.register(BacSi)
class BacSiAdmin(admin.ModelAdmin):
    list_display = (
        'ma_bac_si',
        'ho_ten',
        'so_dien_thoai',
        'email',
        'chuyen_khoa',
        'bang_cap',
    )

    search_fields = ('ho_ten', 'so_dien_thoai', 'email')
    list_filter = ('chuyen_khoa',)


@admin.register(LeTan)
class LeTanAdmin(admin.ModelAdmin):
    list_display = (
        'ma_le_tan',
        'ho_ten',
        'so_dien_thoai',
        'email',
        'ca_truc',
    )

    search_fields = ('ho_ten', 'so_dien_thoai', 'email')
    list_filter = ('ca_truc',)