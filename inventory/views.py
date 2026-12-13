from datetime import timedelta
from functools import wraps
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    Thuoc,
    DichVu,
    LoThuoc,
    PhieuNhap,
    ChiTietPhieuNhap,
    LichSuXuatKho,
)

from .forms import (
    PhieuNhapForm,
    ChiTietPhieuNhapFormSet,
    ThuocForm,
    DichVuForm,
    LoThuocForm,
)

# =====================================================
# KIỂM TRA QUYỀN
# =====================================================

def _get_role(user):

    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role

    except (AttributeError, ObjectDoesNotExist):
        return None
    
def _get_profile(user):
    try:
        return user.profile
    except (AttributeError, ObjectDoesNotExist):
        return None

def roles_required(*allowed_roles):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            role = _get_role(request.user)

            if role not in allowed_roles:
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


# Nhân viên được xem kho
staff_can_view_inventory = roles_required(
    'ADMIN',
    'RECEPTIONIST',
    'DOCTOR',
)


# Nhân viên được quản lý danh mục
staff_can_manage_catalog = roles_required(
    'ADMIN',
    'RECEPTIONIST',
)


# =====================================================
# TRANG TỔNG QUAN KHO
# =====================================================

@staff_can_view_inventory
def inventory_dashboard_view(request):

    today = timezone.localdate()

    thuocs = Thuoc.objects.all()
    dich_vus = DichVu.objects.all()
    lo_thuocs = LoThuoc.objects.all()

    context = {
        'tong_so_thuoc': thuocs.count(),

        'tong_so_dich_vu': dich_vus.count(),

        'thuoc_sap_het': thuocs.filter(
            so_luong_ton__lte=10
        ).count(),

        # Số lô thuốc đã hết hạn còn tồn
        'thuoc_het_han': lo_thuocs.filter(
            han_su_dung__lt=today,
            so_luong_con_lai__gt=0,
        ).count(),

        # Số lô thuốc sắp hết hạn trong 30 ngày
        'thuoc_sap_het_han': lo_thuocs.filter(
            han_su_dung__gte=today,
            han_su_dung__lte=today + timedelta(days=30),
            so_luong_con_lai__gt=0,
        ).count(),

        # Số phiếu nhập đang chờ xác nhận
        'phieu_nhap_cho_xac_nhan': PhieuNhap.objects.filter(
            trang_thai='NHAP'
        ).count(),
    }

    return render(
        request,
        'inventory/inventory_dashboard.html',
        context
    )


# =====================================================
# DANH SÁCH THUỐC
# =====================================================


# =====================================================
# DANH SÁCH THUỐC
# =====================================================

@staff_can_view_inventory
def thuoc_list_view(request):

    query = request.GET.get('q', '').strip()

    thuocs = Thuoc.objects.all().order_by(
        'ten_thuoc'
    )

    if query:
        thuocs = thuocs.filter(
            Q(ten_thuoc__icontains=query)
            | Q(don_vi_tinh__icontains=query)
        )

    paginator = Paginator(thuocs, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'page_obj': page_obj,
        'thuocs': page_obj,
        'query': query,
    }

    return render(
        request,
        'inventory/thuoc_list.html',
        context
    )



# =====================================================
# THÊM THUỐC
# =====================================================

@staff_can_manage_catalog
def thuoc_create_view(request):

    if request.method == 'POST':

        form = ThuocForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Thêm thuốc mới thành công.'
            )

            return redirect('inventory:thuoc_list')

    else:
        form = ThuocForm()

    return render(
        request,
        'inventory/thuoc_form.html',
        {
            'form': form,
            'title': 'Thêm thuốc mới',
            'button_text': 'Thêm thuốc',
        }
    )


# =====================================================
# CHỈNH SỬA THUỐC
# =====================================================

@staff_can_manage_catalog
def thuoc_edit_view(request, pk):

    thuoc = get_object_or_404(
        Thuoc,
        pk=pk
    )

    if request.method == 'POST':

        form = ThuocForm(
            request.POST,
            instance=thuoc
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Cập nhật thông tin thuốc thành công.'
            )

            return redirect('inventory:thuoc_list')

    else:
        form = ThuocForm(instance=thuoc)

    return render(
        request,
        'inventory/thuoc_form.html',
        {
            'form': form,
            'title': 'Chỉnh sửa thuốc',
            'button_text': 'Lưu thay đổi',
            'thuoc': thuoc,
        }
    )


# =====================================================
# DANH SÁCH DỊCH VỤ
# =====================================================


# =====================================================
# DANH SÁCH DỊCH VỤ
# =====================================================

@staff_can_view_inventory
def dich_vu_list_view(request):

    query = request.GET.get('q', '').strip()

    dich_vus = DichVu.objects.all().order_by(
        'ten_dich_vu'
    )

    if query:
        dich_vus = dich_vus.filter(
            Q(ten_dich_vu__icontains=query)
            | Q(loai_dich_vu__icontains=query)
            | Q(mo_ta__icontains=query)
        )

    paginator = Paginator(dich_vus, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'page_obj': page_obj,
        'dich_vus': page_obj,
        'query': query,
    }

    return render(
        request,
        'inventory/dich_vu_list.html',
        context
    )



# =====================================================
# THÊM DỊCH VỤ
# =====================================================

@staff_can_manage_catalog
def dich_vu_create_view(request):

    if request.method == 'POST':

        form = DichVuForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Thêm dịch vụ mới thành công.'
            )

            return redirect('inventory:dich_vu_list')

    else:
        form = DichVuForm()

    return render(
        request,
        'inventory/dich_vu_form.html',
        {
            'form': form,
            'title': 'Thêm dịch vụ mới',
            'button_text': 'Thêm dịch vụ',
        }
    )


# =====================================================
# CHỈNH SỬA DỊCH VỤ
# =====================================================

@staff_can_manage_catalog
def dich_vu_edit_view(request, pk):

    dich_vu = get_object_or_404(
        DichVu,
        pk=pk
    )

    if request.method == 'POST':

        form = DichVuForm(
            request.POST,
            instance=dich_vu
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Cập nhật dịch vụ thành công.'
            )

            return redirect('inventory:dich_vu_list')

    else:
        form = DichVuForm(instance=dich_vu)

    return render(
        request,
        'inventory/dich_vu_form.html',
        {
            'form': form,
            'title': 'Chỉnh sửa dịch vụ',
            'button_text': 'Lưu thay đổi',
            'dich_vu': dich_vu,
        }
    )



# =====================================================
# DANH SÁCH LÔ THUỐC
# =====================================================



@staff_can_view_inventory
def lo_thuoc_list_view(request):

    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'all')

    today = timezone.localdate()
    soon_date = today + timedelta(days=30)

    lo_thuocs = LoThuoc.objects.select_related(
        'thuoc'
    ).all().order_by(
        'han_su_dung',
        'thuoc__ten_thuoc'
    )

    # Tìm kiếm theo tên thuốc hoặc số lô
    if query:
        lo_thuocs = lo_thuocs.filter(
            Q(thuoc__ten_thuoc__icontains=query)
            | Q(so_lo__icontains=query)
        )

    # Lọc theo trạng thái
    if status == 'valid':
        # Còn hạn trên 30 ngày và vẫn còn hàng
        lo_thuocs = lo_thuocs.filter(
            han_su_dung__gt=soon_date,
            so_luong_con_lai__gt=0
        )

    elif status == 'expiring':
        # Sắp hết hạn trong vòng 30 ngày và vẫn còn hàng
        lo_thuocs = lo_thuocs.filter(
            han_su_dung__gte=today,
            han_su_dung__lte=soon_date,
            so_luong_con_lai__gt=0
        )

    elif status == 'expired':
        # Đã hết hạn và vẫn còn hàng tồn
        lo_thuocs = lo_thuocs.filter(
            han_su_dung__lt=today,
            so_luong_con_lai__gt=0
        )

    elif status == 'out_of_stock':
        # Đã hết hàng
        lo_thuocs = lo_thuocs.filter(
            so_luong_con_lai=0
        )

    paginator = Paginator(lo_thuocs, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'page_obj': page_obj,
        'lo_thuocs': page_obj,
        'query': query,
        'status': status,
        'today': today,
        'soon_date': soon_date,
    }

    return render(
        request,
        'inventory/lo_thuoc_list.html',
        context
    )


# =====================================================
# TẠO LÔ THUỐC
# =====================================================

@staff_can_manage_catalog
def lo_thuoc_create_view(request):

    if request.method == 'POST':

        form = LoThuocForm(request.POST)

        if form.is_valid():

            lo_thuoc = form.save(commit=False)

            # Lô mới chưa có hàng tồn.
            # Tồn kho chỉ tăng khi phiếu nhập được xác nhận.
            lo_thuoc.so_luong_con_lai = 0

            lo_thuoc.save()

            messages.success(
                request,
                'Tạo lô thuốc mới thành công. '
                'Số lượng tồn hiện tại bằng 0.'
            )

            return redirect('inventory:lo_thuoc_list')

    else:

        form = LoThuocForm()

    return render(
        request,
        'inventory/lo_thuoc_form.html',
        {
            'form': form,
            'title': 'Tạo lô thuốc mới',
            'button_text': 'Tạo lô thuốc',
        }
    )



# =====================================================
# TẠO PHIẾU NHẬP KHO
# =====================================================

@staff_can_manage_catalog
def phieu_nhap_create_view(request):

    profile = _get_profile(request.user)

    # Phiếu nhập bắt buộc phải có người lập.
    if profile is None:
        messages.error(
            request,
            'Tài khoản chưa có hồ sơ nhân viên. '
            'Không thể tạo phiếu nhập.'
        )
        return redirect('inventory:inventory_dashboard')

    if request.method == 'POST':

        form = PhieuNhapForm(request.POST)

        phieu_nhap = PhieuNhap(
            profile=profile,
            trang_thai='NHAP',
            tong_tien_nhap=Decimal('0.00')
        )

        formset = ChiTietPhieuNhapFormSet(
            request.POST,
            instance=phieu_nhap
        )

        form_valid = form.is_valid()
        formset_valid = formset.is_valid()

        if form_valid and formset_valid:

            try:
                with transaction.atomic():

                    phieu_nhap = form.save(commit=False)
                    phieu_nhap.profile = profile
                    phieu_nhap.trang_thai = 'NHAP'
                    phieu_nhap.tong_tien_nhap = Decimal('0.00')
                    phieu_nhap.save()

                    formset.instance = phieu_nhap
                    formset.save()

                    tong_tien = sum(
                        (
                            chi_tiet.thanh_tien
                            for chi_tiet in phieu_nhap.chi_tiet.all()
                        ),
                        Decimal('0.00')
                    )

                    phieu_nhap.tong_tien_nhap = tong_tien
                    phieu_nhap.save(
                        update_fields=['tong_tien_nhap']
                    )

                messages.success(
                    request,
                    'Tạo phiếu nhập kho thành công.'
                )

                return redirect('inventory:phieu_nhap_list')

            except Exception:
                messages.error(
                    request,
                    'Có lỗi xảy ra khi lưu phiếu nhập kho. '
                    'Vui lòng kiểm tra lại dữ liệu.'
                )

    else:

        form = PhieuNhapForm()

        phieu_nhap = PhieuNhap(
            profile=profile,
            trang_thai='NHAP',
            tong_tien_nhap=Decimal('0.00')
        )

        formset = ChiTietPhieuNhapFormSet(
            instance=phieu_nhap
        )

    return render(
        request,
        'inventory/phieu_nhap_form.html',
        {
            'form': form,
            'formset': formset,
            'title': 'Tạo phiếu nhập kho',
            'button_text': 'Tạo phiếu nhập',
        }
    )


# =====================================================
# DANH SÁCH PHIẾU NHẬP KHO
# =====================================================

@staff_can_view_inventory
def phieu_nhap_list_view(request):

    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'all')

    phieu_nhaps = PhieuNhap.objects.select_related(
        'profile',
        'profile__user'
    ).all().order_by('-ngay_nhap')

    # Tìm kiếm theo mã phiếu hoặc tên nhân viên
    if query:
        if query.isdigit():
            phieu_nhaps = phieu_nhaps.filter(
                Q(pk=int(query))
                | Q(profile__user__username__icontains=query)
            )
        else:
            phieu_nhaps = phieu_nhaps.filter(
                Q(profile__user__username__icontains=query)
                | Q(profile__user__first_name__icontains=query)
                | Q(profile__user__last_name__icontains=query)
            )

    # Lọc theo trạng thái
    if status in ['NHAP', 'DA_XAC_NHAN', 'DA_HUY']:
        phieu_nhaps = phieu_nhaps.filter(
            trang_thai=status
        )

    paginator = Paginator(phieu_nhaps, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'page_obj': page_obj,
        'phieu_nhaps': page_obj,
        'query': query,
        'status': status,
    }

    return render(
        request,
        'inventory/phieu_nhap_list.html',
        context
    )


# =====================================================
# CHI TIẾT PHIẾU NHẬP KHO
# =====================================================

@staff_can_view_inventory
def phieu_nhap_detail_view(request, pk):

    phieu_nhap = get_object_or_404(
        PhieuNhap.objects.select_related(
            'profile__user'
        ).prefetch_related(
            'chi_tiet__lo_thuoc__thuoc'
        ),
        pk=pk
    )

    chi_tiets = phieu_nhap.chi_tiet.select_related(
        'lo_thuoc__thuoc'
    ).all()

    return render(
        request,
        'inventory/phieu_nhap_detail.html',
        {
            'phieu_nhap': phieu_nhap,
            'chi_tiets': chi_tiets,
        }
    )



# =====================================================
# XÁC NHẬN PHIẾU NHẬP KHO
# =====================================================

@staff_can_manage_catalog
@require_POST
def phieu_nhap_confirm_view(request, pk):

    try:

        with transaction.atomic():

            # 1. Khóa phiếu nhập.
            phieu_nhap = PhieuNhap.objects.select_for_update().get(
                pk=pk
            )

            if phieu_nhap.trang_thai != 'NHAP':
                raise ValueError(
                    'Phiếu nhập không còn ở trạng thái đang lập.'
                )

            # 2. Khóa và lấy các dòng chi tiết.
            chi_tiets = list(
                ChiTietPhieuNhap.objects.select_for_update()
                .filter(phieu_nhap=phieu_nhap)
                .order_by('lo_thuoc_id')
            )

            if not chi_tiets:
                raise ValueError(
                    'Phiếu nhập chưa có thuốc. Không thể xác nhận.'
                )

            today = timezone.localdate()

            # 3. Kiểm tra dữ liệu từng dòng.
            for chi_tiet in chi_tiets:

                if chi_tiet.so_luong_nhap <= 0:
                    raise ValueError(
                        'Số lượng nhập phải lớn hơn 0.'
                    )

                if chi_tiet.don_gia_nhap < 0:
                    raise ValueError(
                        'Đơn giá nhập không được âm.'
                    )

            # 4. Khóa các thuốc theo thứ tự ID.
            thuoc_ids = sorted({
                chi_tiet.lo_thuoc.thuoc_id
                for chi_tiet in chi_tiets
            })

            thuocs = list(
                Thuoc.objects.select_for_update()
                .filter(pk__in=thuoc_ids)
                .order_by('pk')
            )

            thuoc_map = {
                thuoc.pk: thuoc
                for thuoc in thuocs
            }

            if len(thuoc_map) != len(thuoc_ids):
                raise ValueError(
                    'Không tìm thấy một hoặc nhiều thuốc trong phiếu nhập.'
                )

            # 5. Khóa các lô thuốc theo thứ tự ID.
            lo_ids = sorted({
                chi_tiet.lo_thuoc_id
                for chi_tiet in chi_tiets
            })

            lo_thuocs = list(
                LoThuoc.objects.select_for_update()
                .filter(pk__in=lo_ids)
                .order_by('pk')
            )

            lo_map = {
                lo.pk: lo
                for lo in lo_thuocs
            }

            if len(lo_map) != len(lo_ids):
                raise ValueError(
                    'Không tìm thấy một hoặc nhiều lô thuốc.'
                )

            # 6. Kiểm tra hạn sử dụng trước khi cập nhật.
            for chi_tiet in chi_tiets:

                lo_thuoc = lo_map[chi_tiet.lo_thuoc_id]

                if lo_thuoc.han_su_dung < today:
                    raise ValueError(
                        f'Lô thuốc {lo_thuoc.so_lo} đã hết hạn. '
                        'Không thể xác nhận phiếu nhập.'
                    )

                if lo_thuoc.thuoc_id not in thuoc_map:
                    raise ValueError(
                        'Không tìm thấy thuốc tương ứng với lô thuốc.'
                    )

            # 7. Cập nhật tồn kho.
            tong_tien = Decimal('0.00')

            for chi_tiet in chi_tiets:

                lo_thuoc = lo_map[chi_tiet.lo_thuoc_id]
                thuoc = thuoc_map[lo_thuoc.thuoc_id]

                so_luong = chi_tiet.so_luong_nhap

                # Tăng tồn kho theo lô.
                lo_thuoc.so_luong_con_lai += so_luong

                lo_thuoc.save(
                    update_fields=['so_luong_con_lai']
                )

                # Tăng tổng tồn kho thuốc.
                thuoc.so_luong_ton += so_luong

                thuoc.save(
                    update_fields=['so_luong_ton']
                )

                # Cộng tiền nhập.
                tong_tien += chi_tiet.thanh_tien

            # 8. Hoàn tất phiếu nhập.
            phieu_nhap.tong_tien_nhap = tong_tien
            phieu_nhap.trang_thai = 'DA_XAC_NHAN'

            phieu_nhap.save(
                update_fields=[
                    'tong_tien_nhap',
                    'trang_thai',
                ]
            )

        messages.success(
            request,
            f'Đã xác nhận phiếu nhập #{phieu_nhap.pk}. '
            'Tồn kho đã được cập nhật thành công.'
        )

    except PhieuNhap.DoesNotExist:

        messages.error(
            request,
            'Không tìm thấy phiếu nhập kho.'
        )

    except (Thuoc.DoesNotExist, LoThuoc.DoesNotExist):

        messages.error(
            request,
            'Không tìm thấy thuốc hoặc lô thuốc trong phiếu nhập.'
        )

    except ValueError as error:

        messages.error(
            request,
            str(error)
        )

    return redirect(
        'inventory:phieu_nhap_detail',
        pk=pk
    )


# =====================================================
# HỦY PHIẾU NHẬP KHO
# =====================================================

@staff_can_manage_catalog
@require_POST
def phieu_nhap_cancel_view(request, pk):

    try:

        with transaction.atomic():

            # Khóa phiếu nhập
            phieu_nhap = PhieuNhap.objects.select_for_update().get(
                pk=pk
            )

            # Chỉ được hủy phiếu đang lập
            if phieu_nhap.trang_thai != 'NHAP':
                raise ValueError(
                    'Chỉ được hủy phiếu nhập đang ở trạng thái lập.'
                )

            # Chuyển trạng thái sang đã hủy
            phieu_nhap.trang_thai = 'DA_HUY'

            phieu_nhap.save(
                update_fields=['trang_thai']
            )

        messages.success(
            request,
            f'Đã hủy phiếu nhập #{phieu_nhap.pk} thành công.'
        )

    except PhieuNhap.DoesNotExist:

        messages.error(
            request,
            'Không tìm thấy phiếu nhập kho.'
        )

    except ValueError as error:

        messages.error(
            request,
            str(error)
        )

    return redirect(
        'inventory:phieu_nhap_detail',
        pk=pk
    )


# =====================================================
# LỊCH SỬ XUẤT KHO
# =====================================================

@staff_can_view_inventory
def lich_su_xuat_kho_list_view(request):

    query = request.GET.get('q', '').strip()
    ly_do = request.GET.get('ly_do', 'all')

    lich_su = LichSuXuatKho.objects.select_related(
        'lo_thuoc',
        'lo_thuoc__thuoc',
        'don_thuoc',
        'profile',
        'profile__user',
    ).all().order_by('-ngay_xuat')

    # Tìm kiếm theo tên thuốc, số lô hoặc nhân viên
    if query:
        lich_su = lich_su.filter(
            Q(lo_thuoc__thuoc__ten_thuoc__icontains=query)
            | Q(lo_thuoc__so_lo__icontains=query)
            | Q(profile__user__username__icontains=query)
        )

    # Lọc theo lý do xuất kho
    if ly_do in ['KE_DON', 'HONG_HUY', 'DIEU_CHINH']:
        lich_su = lich_su.filter(
            ly_do_xuat=ly_do
        )

    paginator = Paginator(lich_su, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    context = {
        'page_obj': page_obj,
        'lich_su': page_obj,
        'query': query,
        'ly_do': ly_do,
    }

    return render(
        request,
        'inventory/lich_su_xuat_kho_list.html',
        context
    )