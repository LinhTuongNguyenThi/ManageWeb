
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import LeTan
from medical.models import BenhAn
from .models import HoaDon
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied

# =====================================================
# KIỂM TRA QUYỀN
# =====================================================

def _get_role(user):
    """Lấy vai trò tài khoản."""

    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role
    except (AttributeError, ObjectDoesNotExist):
        return None


def _can_manage_billing(user):
    """ADMIN và RECEPTIONIST được quản lý hóa đơn."""

    return _get_role(user) in ['ADMIN', 'RECEPTIONIST']


def _can_create_invoice(user):
    """Chỉ lễ tân được lập hóa đơn."""

    return _get_role(user) == 'RECEPTIONIST'


# =====================================================
# TÍNH CHI PHÍ
# =====================================================

def _get_invoice_costs(benh_an):
    """
    Tính riêng tiền thuốc, tiền dịch vụ
    và tổng chi phí của bệnh án.
    """

    tong_tien_thuoc = sum(
        (
            item.so_luong * item.thuoc.don_gia
            for item in benh_an.don_thuocs.select_related(
                'thuoc'
            ).all()
        ),
        Decimal('0.00')
    )

    tong_tien_dich_vu = sum(
        (
            item.so_luong * item.don_gia_ap_dung
            for item in benh_an.chi_tiet_dich_vus.all()
        ),
        Decimal('0.00')
    )

    tong_tien = tong_tien_thuoc + tong_tien_dich_vu

    return {
        'tong_tien_thuoc': tong_tien_thuoc,
        'tong_tien_dich_vu': tong_tien_dich_vu,
        'tong_tien': tong_tien,
    }


def _get_invoice_total(benh_an):
    """Tương thích với những nơi cần lấy riêng tổng tiền."""

    return _get_invoice_costs(benh_an)['tong_tien']


# =====================================================
# DANH SÁCH HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_list_view(request):
    """Danh sách hóa đơn."""

    if not _can_manage_billing(request.user):
        raise PermissionDenied(
            'Bạn không có quyền xem danh sách hóa đơn.'
        )

    hoa_dons = HoaDon.objects.select_related(
        'benh_an',
        'benh_an__lich_hen',
        'benh_an__lich_hen__thu_cung',
        'benh_an__lich_hen__thu_cung__chu_nuoi',
        'le_tan',
        'le_tan__profile',
    )

    keyword = request.GET.get('q', '').strip()
    trang_thai = request.GET.get('status', '').strip()

    # Tìm kiếm theo tên thú cưng, chủ nuôi hoặc mã hóa đơn.
    if keyword:
        search_filter = (
            Q(
                benh_an__lich_hen__thu_cung__ten_thu_cung__icontains=keyword
            )
            | Q(
                benh_an__lich_hen__thu_cung__chu_nuoi__ho_ten__icontains=keyword
            )
        )

        if keyword.isdigit():
            search_filter |= Q(ma_hoa_don=int(keyword))

        hoa_dons = hoa_dons.filter(search_filter)

    # Lọc theo trạng thái.
    valid_statuses = [
        choice[0]
        for choice in HoaDon.TRANG_THAI_CHOICES
    ]

    if trang_thai in valid_statuses:
        hoa_dons = hoa_dons.filter(
            trang_thai_thanh_toan=trang_thai
        )

    # Phân trang: 10 hóa đơn mỗi trang.
    paginator = Paginator(hoa_dons, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'billing/billing_list.html', {
        'hoa_dons': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
        'keyword': keyword,
        'trang_thai': trang_thai,
        'trang_thai_choices': HoaDon.TRANG_THAI_CHOICES,
        'total_count': paginator.count,
    })


# =====================================================
# LẬP HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_create_view(request, benh_an_id):
    """Lập hóa đơn từ bệnh án."""

    if not _can_create_invoice(request.user):
        raise PermissionDenied(
            'Chỉ lễ tân mới được phép lập hóa đơn.'
        )

    benh_an = get_object_or_404(
        BenhAn.objects.select_related(
            'lich_hen',
            'lich_hen__thu_cung',
            'lich_hen__thu_cung__chu_nuoi',
            'lich_hen__bac_si',
        ),
        pk=benh_an_id,
    )

    # Kiểm tra hóa đơn chưa bị hủy.
    hoa_don_cu = HoaDon.objects.filter(
        benh_an=benh_an
    ).exclude(
        trang_thai_thanh_toan='DA_HUY'
    ).first()

    if hoa_don_cu:
        messages.warning(
            request,
            'Bệnh án này đã có hóa đơn chưa bị hủy. '
            'Bạn không thể lập thêm hóa đơn.'
        )

        return redirect(
            'billing:detail',
            pk=hoa_don_cu.pk
        )

    if request.method == 'POST':

        phuong_thuc = request.POST.get(
            'phuong_thuc_thanh_toan',
            ''
        )

        valid_methods = [
            choice[0]
            for choice in HoaDon.PHUONG_THUC_CHOICES
        ]

        if phuong_thuc not in valid_methods:
            messages.error(
                request,
                'Vui lòng chọn phương thức thanh toán hợp lệ.'
            )

            return redirect(
                'billing:create',
                benh_an_id=benh_an.pk
            )

        # Tìm hồ sơ lễ tân của tài khoản đang đăng nhập.
        le_tan = LeTan.objects.filter(
            profile__user=request.user
        ).first()

        if not le_tan:
            messages.error(
                request,
                'Tài khoản của bạn chưa được liên kết với hồ sơ lễ tân. '
                'Vui lòng liên hệ quản trị viên.'
            )

            return redirect(
                'billing:create',
                benh_an_id=benh_an.pk
            )

        # Khóa bệnh án để tránh hai yêu cầu đồng thời
        # cùng lập hóa đơn cho một bệnh án.
        with transaction.atomic():

            benh_an_khoa = get_object_or_404(
                BenhAn.objects.select_for_update(),
                pk=benh_an_id,
            )

            # Kiểm tra lại sau khi đã khóa bệnh án.
            hoa_don_cu = HoaDon.objects.filter(
                benh_an=benh_an_khoa
            ).exclude(
                trang_thai_thanh_toan='DA_HUY'
            ).first()

            if hoa_don_cu:
                hoa_don = hoa_don_cu
                da_ton_tai = True

            else:
                chi_phi = _get_invoice_costs(
                    benh_an_khoa
                )

                hoa_don = HoaDon.objects.create(
                    benh_an=benh_an_khoa,
                    le_tan=le_tan,
                    tong_tien=chi_phi['tong_tien'],
                    phuong_thuc_thanh_toan=phuong_thuc,
                    trang_thai_thanh_toan='CHUA_THANH_TOAN',
                )

                da_ton_tai = False

        if da_ton_tai:
            messages.warning(
                request,
                'Một hóa đơn khác đã được lập cho bệnh án này. '
                'Đang chuyển đến hóa đơn hiện có.'
            )
        else:
            messages.success(
                request,
                'Lập hóa đơn thành công.'
            )

        return redirect(
            'billing:detail',
            pk=hoa_don.pk
        )

    # Tính riêng tiền thuốc, tiền dịch vụ và tổng tiền
    # để hiển thị trên trang lập hóa đơn.
    chi_phi = _get_invoice_costs(benh_an)

    return render(request, 'billing/billing_create.html', {
        'benh_an': benh_an,
        'tong_tien': chi_phi['tong_tien'],
        'tong_tien_thuoc': chi_phi['tong_tien_thuoc'],
        'tong_tien_dich_vu': chi_phi['tong_tien_dich_vu'],
        'phuong_thuc_choices': HoaDon.PHUONG_THUC_CHOICES,
    })


# =====================================================
# CHI TIẾT HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_detail_view(request, pk):
    """Xem chi tiết hóa đơn."""

    if not _can_manage_billing(request.user):
        raise PermissionDenied(
            'Bạn không có quyền xem hóa đơn này.'
        )

    hoa_don = get_object_or_404(
        HoaDon.objects.select_related(
            'benh_an',
            'benh_an__lich_hen',
            'benh_an__lich_hen__thu_cung',
            'benh_an__lich_hen__thu_cung__chu_nuoi',
            'benh_an__lich_hen__bac_si',
            'le_tan',
            'le_tan__profile',
        ).prefetch_related(
            'benh_an__don_thuocs__thuoc',
            'benh_an__chi_tiet_dich_vus__dich_vu',
        ),
        pk=pk,
    )

    # Chuẩn bị danh sách thuốc.
    thuoc_items = []
    tong_tien_thuoc = Decimal('0.00')

    for item in hoa_don.benh_an.don_thuocs.all():

        don_gia = item.thuoc.don_gia
        thanh_tien = don_gia * item.so_luong

        thuoc_items.append({
            'ten_thuoc': item.thuoc.ten_thuoc,
            'don_vi_tinh': item.thuoc.don_vi_tinh,
            'so_luong': item.so_luong,
            'don_gia': don_gia,
            'thanh_tien': thanh_tien,
        })

        tong_tien_thuoc += thanh_tien

    # Chuẩn bị danh sách dịch vụ.
    dich_vu_items = []
    tong_tien_dich_vu = Decimal('0.00')

    for item in hoa_don.benh_an.chi_tiet_dich_vus.all():

        don_gia = item.don_gia_ap_dung
        thanh_tien = don_gia * item.so_luong

        dich_vu_items.append({
            'ten_dich_vu': item.dich_vu.ten_dich_vu,
            'so_luong': item.so_luong,
            'don_gia': don_gia,
            'thanh_tien': thanh_tien,
        })

        tong_tien_dich_vu += thanh_tien

    tong_chi_phi_hien_tai = (
        tong_tien_thuoc + tong_tien_dich_vu
    )

    ghi_chu_gia_thuoc = (
        'Đơn giá thuốc hiển thị là giá hiện tại trong kho. '
        'Tổng tiền hóa đơn được lưu tại thời điểm lập hóa đơn '
        'và không tự động thay đổi khi giá thuốc thay đổi.'
    )

    return render(request, 'billing/billing_detail.html', {
        'hoa_don': hoa_don,
        'thuoc_items': thuoc_items,
        'dich_vu_items': dich_vu_items,
        'tong_tien_thuoc': tong_tien_thuoc,
        'tong_tien_dich_vu': tong_tien_dich_vu,
        'tong_chi_phi_hien_tai': tong_chi_phi_hien_tai,
        'ghi_chu_gia_thuoc': ghi_chu_gia_thuoc,
    })


# =====================================================
# XÁC NHẬN THANH TOÁN
# =====================================================

@login_required(login_url='accounts:login')
@require_POST
def hoa_don_payment_view(request, pk):
    """Xác nhận thanh toán hóa đơn."""

    if not _can_manage_billing(request.user):
        raise PermissionDenied(
            'Bạn không có quyền cập nhật thanh toán.'
        )

    with transaction.atomic():

        hoa_don = get_object_or_404(
            HoaDon.objects.select_for_update(),
            pk=pk,
        )

        if hoa_don.trang_thai_thanh_toan == 'DA_HUY':

            messages.error(
                request,
                'Không thể thanh toán hóa đơn đã hủy.'
            )

        elif hoa_don.trang_thai_thanh_toan == 'DA_THANH_TOAN':

            messages.warning(
                request,
                'Hóa đơn này đã được thanh toán trước đó.'
            )

        else:

            phuong_thuc = request.POST.get(
                'phuong_thuc_thanh_toan',
                hoa_don.phuong_thuc_thanh_toan
            )

            valid_methods = [
                choice[0]
                for choice in HoaDon.PHUONG_THUC_CHOICES
            ]

            if phuong_thuc not in valid_methods:

                messages.error(
                    request,
                    'Phương thức thanh toán không hợp lệ.'
                )

            else:

                hoa_don.phuong_thuc_thanh_toan = phuong_thuc
                hoa_don.trang_thai_thanh_toan = 'DA_THANH_TOAN'

                hoa_don.save(update_fields=[
                    'phuong_thuc_thanh_toan',
                    'trang_thai_thanh_toan',
                ])

                messages.success(
                    request,
                    'Xác nhận thanh toán thành công.'
                )

    return redirect(
        'billing:detail',
        pk=pk
    )


# =====================================================
# HỦY HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
@require_POST
def hoa_don_cancel_view(request, pk):
    """Hủy hóa đơn chưa thanh toán."""

    if not _can_manage_billing(request.user):
        raise PermissionDenied(
            'Bạn không có quyền hủy hóa đơn.'
        )

    with transaction.atomic():

        hoa_don = get_object_or_404(
            HoaDon.objects.select_for_update(),
            pk=pk,
        )

        if hoa_don.trang_thai_thanh_toan == 'DA_THANH_TOAN':

            messages.error(
                request,
                'Không thể hủy hóa đơn đã thanh toán.'
            )

        elif hoa_don.trang_thai_thanh_toan == 'DA_HUY':

            messages.warning(
                request,
                'Hóa đơn này đã được hủy trước đó.'
            )

        else:

            hoa_don.trang_thai_thanh_toan = 'DA_HUY'

            hoa_don.save(update_fields=[
                'trang_thai_thanh_toan'
            ])

            messages.success(
                request,
                'Hủy hóa đơn thành công.'
            )

    return redirect(
        'billing:detail',
        pk=pk
    )
