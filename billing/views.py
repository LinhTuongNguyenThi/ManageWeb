
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import LeTan
from medical.models import BenhAn, DonThuoc, ChiTietDichVu

from .models import HoaDon, ChiTietHoaDon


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
    Tính tiền thuốc, tiền dịch vụ và tổng chi phí.

    Sử dụng đơn giá đã lưu tại thời điểm kê đơn
    hoặc thêm dịch vụ.
    """

    tong_tien_thuoc = sum(
        (
            item.so_luong * item.don_gia_ap_dung
            for item in benh_an.don_thuocs.all()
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

    return {
        'tong_tien_thuoc': tong_tien_thuoc,
        'tong_tien_dich_vu': tong_tien_dich_vu,
        'tong_tien': tong_tien_thuoc + tong_tien_dich_vu,
    }


def _has_invoice_items(benh_an):
    """Kiểm tra bệnh án có ít nhất một thuốc hoặc dịch vụ."""

    return (
        benh_an.don_thuocs.exists()
        or benh_an.chi_tiet_dich_vus.exists()
    )


def _get_active_invoice(benh_an):
    """
    Lấy hóa đơn chưa bị hủy của bệnh án.

    Một bệnh án chỉ được có một hóa đơn đang hoạt động.
    """

    return HoaDon.objects.filter(
        benh_an=benh_an
    ).exclude(
        trang_thai_thanh_toan='DA_HUY'
    ).first()


# =====================================================
# TẠO CHI TIẾT HÓA ĐƠN
# =====================================================

def _create_invoice_details(hoa_don, benh_an):
    """
    Tạo bản chụp các khoản thuốc và dịch vụ tại thời điểm
    lập hóa đơn.

    Sau khi tạo, chi tiết hóa đơn không phụ thuộc vào
    tên hoặc giá hiện tại trong danh mục thuốc, dịch vụ.
    """

    chi_tiet_list = []

    # -------------------------------------------------
    # CHI TIẾT THUỐC
    # -------------------------------------------------

    don_thuocs = DonThuoc.objects.filter(
        benh_an=benh_an
    ).select_related(
        'thuoc'
    )

    for item in don_thuocs:

        don_gia = item.don_gia_ap_dung
        so_luong = item.so_luong

        chi_tiet_list.append(
            ChiTietHoaDon(
                hoa_don=hoa_don,
                loai_hang='THUOC',
                ten_hang=item.thuoc.ten_thuoc,
                don_vi_tinh=item.thuoc.don_vi_tinh or '',
                so_luong=so_luong,
                don_gia=don_gia,
                thanh_tien=don_gia * so_luong,
            )
        )

    # -------------------------------------------------
    # CHI TIẾT DỊCH VỤ
    # -------------------------------------------------

    chi_tiet_dich_vus = ChiTietDichVu.objects.filter(
        benh_an=benh_an
    ).select_related(
        'dich_vu'
    )

    for item in chi_tiet_dich_vus:

        don_gia = item.don_gia_ap_dung
        so_luong = item.so_luong

        chi_tiet_list.append(
            ChiTietHoaDon(
                hoa_don=hoa_don,
                loai_hang='DICH_VU',
                ten_hang=item.dich_vu.ten_dich_vu,
                don_vi_tinh='',
                so_luong=so_luong,
                don_gia=don_gia,
                thanh_tien=don_gia * so_luong,
            )
        )

    if chi_tiet_list:
        ChiTietHoaDon.objects.bulk_create(
            chi_tiet_list
        )


# =====================================================
# DANH SÁCH HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_list_view(request):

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
    ).order_by(
        '-ngay_lap',
        '-pk'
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
            search_filter |= Q(
                ma_hoa_don=int(keyword)
            )

        hoa_dons = hoa_dons.filter(search_filter)

    # Lọc trạng thái hóa đơn.
    valid_statuses = [
        choice[0]
        for choice in HoaDon.TRANG_THAI_CHOICES
    ]

    if trang_thai in valid_statuses:
        hoa_dons = hoa_dons.filter(
            trang_thai_thanh_toan=trang_thai
        )

    # Phân trang.
    paginator = Paginator(hoa_dons, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'billing/billing_list.html',
        {
            'hoa_dons': page_obj,
            'page_obj': page_obj,
            'paginator': paginator,
            'keyword': keyword,
            'trang_thai': trang_thai,
            'trang_thai_choices': HoaDon.TRANG_THAI_CHOICES,
            'total_count': paginator.count,
        }
    )


# =====================================================
# LẬP HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_create_view(request, benh_an_id):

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

    # Chỉ lập hóa đơn cho lịch hẹn đã hoàn thành.
    if benh_an.lich_hen.trang_thai != 'HOAN_THANH':

        messages.warning(
            request,
            'Chỉ có thể lập hóa đơn sau khi lịch hẹn đã hoàn thành.'
        )

        return redirect(
            'medical:detail',
            pk=benh_an.pk
        )

    # Kiểm tra hóa đơn hiện có chưa bị hủy.
    hoa_don_cu = _get_active_invoice(benh_an)

    if hoa_don_cu:

        messages.warning(
            request,
            'Bệnh án này đã có hóa đơn chưa bị hủy.'
        )

        return redirect(
            'billing:detail',
            pk=hoa_don_cu.pk
        )

    # Kiểm tra bệnh án có thuốc hoặc dịch vụ.
    if not _has_invoice_items(benh_an):

        messages.warning(
            request,
            'Bệnh án chưa có thuốc hoặc dịch vụ. '
            'Không thể lập hóa đơn trống.'
        )

        return redirect(
            'medical:detail',
            pk=benh_an.pk
        )

    # =================================================
    # XỬ LÝ KHI GỬI FORM
    # =================================================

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

        # Tìm hồ sơ lễ tân của tài khoản hiện tại.
        le_tan = LeTan.objects.filter(
            profile__user=request.user
        ).first()

        if not le_tan:

            messages.error(
                request,
                'Tài khoản chưa được liên kết với hồ sơ lễ tân. '
                'Vui lòng liên hệ quản trị viên.'
            )

            return redirect(
                'billing:create',
                benh_an_id=benh_an.pk
            )

        da_ton_tai = False

        # Khóa bệnh án để đồng bộ với thao tác thêm thuốc,
        # thêm dịch vụ và lập hóa đơn.
        with transaction.atomic():

            benh_an_khoa = get_object_or_404(
                BenhAn.objects.select_for_update().select_related(
                    'lich_hen'
                ),
                pk=benh_an_id,
            )

            # Kiểm tra lại trạng thái lịch hẹn.
            if benh_an_khoa.lich_hen.trang_thai != 'HOAN_THANH':

                messages.error(
                    request,
                    'Lịch hẹn chưa hoàn thành. Không thể lập hóa đơn.'
                )

                return redirect(
                    'medical:detail',
                    pk=benh_an_khoa.pk
                )

            # Kiểm tra lại hóa đơn sau khi đã khóa bệnh án.
            hoa_don_cu = _get_active_invoice(
                benh_an_khoa
            )

            if hoa_don_cu:

                hoa_don = hoa_don_cu
                da_ton_tai = True

            else:

                # Kiểm tra lại các khoản cần thanh toán.
                if not _has_invoice_items(benh_an_khoa):

                    messages.error(
                        request,
                        'Bệnh án chưa có thuốc hoặc dịch vụ. '
                        'Không thể lập hóa đơn trống.'
                    )

                    return redirect(
                        'medical:detail',
                        pk=benh_an_khoa.pk
                    )

                # Tính tổng chi phí trong transaction.
                chi_phi = _get_invoice_costs(
                    benh_an_khoa
                )

                # Tạo hóa đơn.
                hoa_don = HoaDon.objects.create(
                    benh_an=benh_an_khoa,
                    le_tan=le_tan,
                    tong_tien=chi_phi['tong_tien'],
                    phuong_thuc_thanh_toan=phuong_thuc,
                    trang_thai_thanh_toan='CHUA_THANH_TOAN',
                )

                # Tạo bản chụp chi tiết hóa đơn.
                _create_invoice_details(
                    hoa_don,
                    benh_an_khoa
                )

        # =================================================
        # THÔNG BÁO KẾT QUẢ
        # =================================================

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

    # =================================================
    # HIỂN THỊ FORM LẬP HÓA ĐƠN
    # =================================================

    chi_phi = _get_invoice_costs(benh_an)

    return render(
        request,
        'billing/billing_create.html',
        {
            'benh_an': benh_an,
            'tong_tien': chi_phi['tong_tien'],
            'tong_tien_thuoc': chi_phi['tong_tien_thuoc'],
            'tong_tien_dich_vu': chi_phi['tong_tien_dich_vu'],
            'phuong_thuc_choices': HoaDon.PHUONG_THUC_CHOICES,
        }
    )


# =====================================================
# CHI TIẾT HÓA ĐƠN
# =====================================================

@login_required(login_url='accounts:login')
def hoa_don_detail_view(request, pk):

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
            'chi_tiets'
        ),
        pk=pk,
    )

    # Lấy chi tiết từ bảng CHI_TIET_HOA_DON.
    # Không truy vấn tên hoặc đơn giá hiện tại trong danh mục.

    chi_tiets = hoa_don.chi_tiets.all()

    thuoc_items = []
    dich_vu_items = []

    tong_tien_thuoc = Decimal('0.00')
    tong_tien_dich_vu = Decimal('0.00')

    for item in chi_tiets:

        dong_hang = {
            'ten_thuoc': item.ten_hang,
            'ten_dich_vu': item.ten_hang,
            'don_vi_tinh': item.don_vi_tinh,
            'so_luong': item.so_luong,
            'don_gia': item.don_gia,
            'thanh_tien': item.thanh_tien,
        }

        if item.loai_hang == 'THUOC':

            thuoc_items.append(dong_hang)
            tong_tien_thuoc += item.thanh_tien

        elif item.loai_hang == 'DICH_VU':

            dich_vu_items.append(dong_hang)
            tong_tien_dich_vu += item.thanh_tien

    tong_chi_phi_hien_tai = (
        tong_tien_thuoc + tong_tien_dich_vu
    )

    # Tổng tiền cố định tại thời điểm lập hóa đơn.
    tong_tien_da_luu = hoa_don.tong_tien

    ghi_chu_gia_thuoc = (
        'Tên hàng hóa, đơn vị tính, số lượng và đơn giá '
        'được lưu cố định tại thời điểm lập hóa đơn. '
        'Việc thay đổi tên hoặc giá trong danh mục thuốc, dịch vụ '
        'không làm thay đổi nội dung hóa đơn đã lập.'
    )

    return render(
        request,
        'billing/billing_detail.html',
        {
            'hoa_don': hoa_don,
            'thuoc_items': thuoc_items,
            'dich_vu_items': dich_vu_items,
            'tong_tien_thuoc': tong_tien_thuoc,
            'tong_tien_dich_vu': tong_tien_dich_vu,
            'tong_chi_phi_hien_tai': tong_chi_phi_hien_tai,
            'tong_tien_da_luu': tong_tien_da_luu,
            'ghi_chu_gia_thuoc': ghi_chu_gia_thuoc,
            'phuong_thuc_choices': HoaDon.PHUONG_THUC_CHOICES,
        }
    )


# =====================================================
# XÁC NHẬN THANH TOÁN
# =====================================================

@login_required(login_url='accounts:login')
@require_POST
def hoa_don_payment_view(request, pk):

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

                hoa_don.save(
                    update_fields=[
                        'phuong_thuc_thanh_toan',
                        'trang_thai_thanh_toan',
                    ]
                )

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

            hoa_don.save(
                update_fields=[
                    'trang_thai_thanh_toan',
                ]
            )

            messages.success(
                request,
                'Hủy hóa đơn thành công.'
            )

    return redirect(
        'billing:detail',
        pk=pk
    )
