
from decimal import Decimal

from django.db import migrations


def populate_invoice_details(apps, schema_editor):
    HoaDon = apps.get_model('billing', 'HoaDon')
    ChiTietHoaDon = apps.get_model('billing', 'ChiTietHoaDon')
    DonThuoc = apps.get_model('medical', 'DonThuoc')
    ChiTietDichVu = apps.get_model('medical', 'ChiTietDichVu')

    db_alias = schema_editor.connection.alias

    for hoa_don in HoaDon.objects.using(db_alias).all().iterator():

        # Tránh tạo trùng nếu hóa đơn đã có chi tiết.
        if ChiTietHoaDon.objects.using(db_alias).filter(
            hoa_don_id=hoa_don.pk
        ).exists():
            continue

        benh_an_id = hoa_don.benh_an_id

        chi_tiet_list = []

        # Sao lưu các dòng thuốc.
        don_thuocs = (
            DonThuoc.objects.using(db_alias)
            .filter(benh_an_id=benh_an_id)
            .select_related('thuoc')
        )

        for item in don_thuocs:
            don_gia = item.don_gia_ap_dung or Decimal('0')
            so_luong = item.so_luong

            chi_tiet_list.append(
                ChiTietHoaDon(
                    hoa_don_id=hoa_don.pk,
                    loai_hang='THUOC',
                    ten_hang=item.thuoc.ten_thuoc,
                    don_vi_tinh=item.thuoc.don_vi_tinh or '',
                    so_luong=so_luong,
                    don_gia=don_gia,
                    thanh_tien=don_gia * so_luong,
                )
            )

        # Sao lưu các dòng dịch vụ.
        dich_vus = (
            ChiTietDichVu.objects.using(db_alias)
            .filter(benh_an_id=benh_an_id)
            .select_related('dich_vu')
        )

        for item in dich_vus:
            don_gia = item.don_gia_ap_dung or Decimal('0')
            so_luong = item.so_luong

            chi_tiet_list.append(
                ChiTietHoaDon(
                    hoa_don_id=hoa_don.pk,
                    loai_hang='DICH_VU',
                    ten_hang=item.dich_vu.ten_dich_vu,
                    don_vi_tinh='',
                    so_luong=so_luong,
                    don_gia=don_gia,
                    thanh_tien=don_gia * so_luong,
                )
            )

        if chi_tiet_list:
            ChiTietHoaDon.objects.using(db_alias).bulk_create(
                chi_tiet_list
            )


class Migration(migrations.Migration):

    dependencies = [
        ('billing', '0002_chitiethoadon'),
        ('medical', '0003_alter_donthuoc_don_gia_ap_dung'),
        ('inventory', '0002_alter_dichvu_options_alter_thuoc_options_lothuoc_and_more'),
    ]

    operations = [
        migrations.RunPython(
            populate_invoice_details,
            migrations.RunPython.noop,
        ),
    ]
