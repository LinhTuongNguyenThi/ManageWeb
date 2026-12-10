from django.contrib import admin
from .models import LichHen


@admin.register(LichHen)
class LichHenAdmin(admin.ModelAdmin):

    list_display = (
        'ma_lich_hen',
        'thu_cung',
        'bac_si',
        'le_tan',
        'ngay_gio_hen',
        'trang_thai',
    )

    list_filter = (
        'trang_thai',
        'ngay_gio_hen',
    )

    search_fields = (
        'thu_cung__ten_thu_cung',
        'thu_cung__chu_nuoi__ho_ten',
        'bac_si__ho_ten',
        'le_tan__ho_ten',
    )

    date_hierarchy = 'ngay_gio_hen'