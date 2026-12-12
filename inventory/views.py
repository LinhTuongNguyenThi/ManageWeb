
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404

from .models import Thuoc, DichVu
from .forms import ThuocForm, DichVuForm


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


def _require_admin(user):

    return _get_role(user) == 'ADMIN'


def admin_required(view_func):

    @login_required
    def wrapper(request, *args, **kwargs):

        if not _require_admin(request.user):
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


# =====================================================
# TRANG TỔNG QUAN KHO
# =====================================================

@admin_required
def inventory_dashboard_view(request):

    thuocs = Thuoc.objects.all()
    dich_vus = DichVu.objects.all()

    context = {
        'tong_so_thuoc': thuocs.count(),

        'tong_so_dich_vu': dich_vus.count(),

        'thuoc_sap_het': thuocs.filter(
            so_luong_ton__lte=10
        ).count(),

        'thuoc_het_han': thuocs.filter(
            han_su_dung__lt=__import__(
                'django.utils.timezone',
                fromlist=['localdate']
            ).localdate()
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

@admin_required
def thuoc_list_view(request):

    query = request.GET.get('q', '').strip()

    thuocs = Thuoc.objects.all().order_by('ten_thuoc')

    if query:

        thuocs = thuocs.filter(
            Q(ten_thuoc__icontains=query)
            | Q(don_vi_tinh__icontains=query)
        )

    paginator = Paginator(thuocs, 10)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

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

@admin_required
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

@admin_required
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

@admin_required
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

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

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

@admin_required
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

@admin_required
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
