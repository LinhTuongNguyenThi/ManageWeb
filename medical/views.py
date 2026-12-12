
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from appointments.models import LichHen
from inventory.models import Thuoc
from .models import BenhAn, DonThuoc, ChiTietDichVu
from .forms import BenhAnForm, DonThuocForm, ChiTietDichVuForm


def _get_role(user):
    """Lấy vai trò của tài khoản."""
    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role
    except Exception:
        return None


def _is_assigned_doctor(user, appointment):
    """Kiểm tra bác sĩ đang đăng nhập có được phân công vào lịch hẹn không."""
    if not appointment.bac_si:
        return False

    return appointment.bac_si.profile.user_id == user.id


def _can_view_medical(user, appointment):
    """Kiểm tra quyền xem bệnh án."""
    role = _get_role(user)

    if role in ['ADMIN', 'RECEPTIONIST']:
        return True

    if role == 'DOCTOR':
        return _is_assigned_doctor(user, appointment)

    return False


def _can_manage_medical(user, appointment):
    """Chỉ quản trị viên và bác sĩ được phân công mới được sửa bệnh án."""
    role = _get_role(user)

    if role == 'ADMIN':
        return True

    if role == 'DOCTOR':
        return _is_assigned_doctor(user, appointment)

    return False


@login_required(login_url='accounts:login')
def benh_an_list_view(request):
    """Danh sách các bệnh án."""
    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST', 'DOCTOR']:
        raise PermissionDenied(
            'Bạn không có quyền xem danh sách bệnh án.'
        )

    benh_ans = BenhAn.objects.select_related(
        'lich_hen',
        'lich_hen__thu_cung',
        'lich_hen__thu_cung__chu_nuoi',
        'lich_hen__bac_si',
    )

    if role == 'DOCTOR':
        benh_ans = benh_ans.filter(
            lich_hen__bac_si__profile__user=request.user
        )

    keyword = request.GET.get('q', '').strip()

    if keyword:
        benh_ans = benh_ans.filter(
            lich_hen__thu_cung__ten_thu_cung__icontains=keyword
        )

    return render(request, 'medical/medical_list.html', {
        'benh_ans': benh_ans,
        'keyword': keyword,
        'role': role,
    })


@login_required(login_url='accounts:login')
def benh_an_create_view(request, appointment_id):
    """Tạo bệnh án cho một lịch hẹn."""
    appointment = get_object_or_404(
        LichHen.objects.select_related(
            'bac_si',
            'thu_cung',
            'thu_cung__chu_nuoi',
        ),
        pk=appointment_id,
    )

    if not _can_manage_medical(request.user, appointment):
        raise PermissionDenied(
            'Bạn không có quyền tạo bệnh án này.'
        )

    if appointment.trang_thai not in ['DA_XAC_NHAN', 'HOAN_THANH']:
        messages.error(
            request,
            'Chỉ có thể tạo bệnh án cho lịch hẹn đã xác nhận hoặc hoàn thành.'
        )
        return redirect(
            'appointments:detail',
            pk=appointment.pk
        )

    benh_an_cu = BenhAn.objects.filter(
        lich_hen=appointment
    ).first()

    if benh_an_cu:
        messages.warning(
            request,
            'Lịch hẹn này đã có bệnh án.'
        )
        return redirect(
            'medical:detail',
            pk=benh_an_cu.pk
        )

    if request.method == 'POST':
        form = BenhAnForm(request.POST)

        if form.is_valid():
            benh_an = form.save(commit=False)
            benh_an.lich_hen = appointment
            benh_an.save()

            messages.success(
                request,
                'Tạo bệnh án thành công.'
            )

            return redirect(
                'medical:detail',
                pk=benh_an.pk
            )
    else:
        form = BenhAnForm(initial={
            'ngay_kham': timezone.localdate(),
        })

    return render(request, 'medical/medical_form.html', {
        'form': form,
        'appointment': appointment,
        'page_title': 'Tạo bệnh án',
    })



@login_required(login_url='accounts:login')
def benh_an_detail_view(request, pk):
    """Xem chi tiết bệnh án và tổng hợp chi phí."""

    benh_an = get_object_or_404(
        BenhAn.objects.select_related(
            'lich_hen',
            'lich_hen__thu_cung',
            'lich_hen__thu_cung__chu_nuoi',
            'lich_hen__bac_si',
            'lich_hen__le_tan',
        ).prefetch_related(
            'don_thuocs__thuoc',
            'chi_tiet_dich_vus__dich_vu',
            'hoa_dons',
        ),
        pk=pk,
    )

    if not _can_view_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền xem bệnh án này.'
        )

    role = _get_role(request.user)

    can_manage = _can_manage_medical(
        request.user,
        benh_an.lich_hen
    )

    medicine_form = DonThuocForm()
    service_form = ChiTietDichVuForm()

    # Tính tổng tiền thuốc theo đơn giá hiện tại trong kho.
    tong_tien_thuoc = sum(
        (
            item.so_luong * item.thuoc.don_gia
            for item in benh_an.don_thuocs.all()
        ),
        Decimal('0.00')
    )

    # Tính tổng tiền dịch vụ theo đơn giá đã lưu.
    tong_tien_dich_vu = sum(
        (
            item.so_luong * item.don_gia_ap_dung
            for item in benh_an.chi_tiet_dich_vus.all()
        ),
        Decimal('0.00')
    )

    # Tổng chi phí bệnh án.
    tong_chi_phi = (
        tong_tien_thuoc + tong_tien_dich_vu
    )

    context = {
        'benh_an': benh_an,
        'medical_record': benh_an,

        'role': role,
        'can_manage': can_manage,
        'can_edit': can_manage,

        'don_thuoc_form': medicine_form,
        'medicine_form': medicine_form,

        'dich_vu_form': service_form,
        'service_form': service_form,

        'tong_tien_thuoc': tong_tien_thuoc,
        'tong_tien_dich_vu': tong_tien_dich_vu,
        'tong_chi_phi': tong_chi_phi,
    }

    return render(
        request,
        'medical/medical_detail.html',
        context
    )



@login_required(login_url='accounts:login')
@require_POST
def don_thuoc_add_view(request, pk):
    """Thêm thuốc vào bệnh án và cập nhật tồn kho."""
    benh_an = get_object_or_404(
        BenhAn.objects.select_related('lich_hen'),
        pk=pk,
    )

    if not _can_manage_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền kê đơn thuốc.'
        )

    form = DonThuocForm(request.POST)

    if not form.is_valid():
        messages.error(
            request,
            'Thông tin thuốc chưa hợp lệ. Vui lòng kiểm tra lại.'
        )
        return redirect(
            'medical:detail',
            pk=pk
        )

    thuoc_da_chon = form.cleaned_data['thuoc']
    so_luong = form.cleaned_data['so_luong']
    huong_dan = form.cleaned_data['huong_dan_su_dung']

    try:
        with transaction.atomic():
            thuoc = Thuoc.objects.select_for_update().get(
                pk=thuoc_da_chon.pk
            )

            if thuoc.han_su_dung < timezone.localdate():
                messages.error(
                    request,
                    'Thuốc đã hết hạn sử dụng.'
                )
                return redirect(
                    'medical:detail',
                    pk=pk
                )

            if thuoc.so_luong_ton < so_luong:
                messages.error(
                    request,
                    f'Kho chỉ còn {thuoc.so_luong_ton} '
                    f'{thuoc.don_vi_tinh}.'
                )
                return redirect(
                    'medical:detail',
                    pk=pk
                )

            # Tạo chi tiết đơn thuốc.
            DonThuoc.objects.create(
                benh_an=benh_an,
                thuoc=thuoc,
                so_luong=so_luong,
                huong_dan_su_dung=huong_dan,
            )

            # Cập nhật tồn kho.
            thuoc.so_luong_ton -= so_luong
            thuoc.save(
                update_fields=['so_luong_ton']
            )

        messages.success(
            request,
            'Thêm thuốc vào đơn thành công và đã cập nhật tồn kho.'
        )

    except Thuoc.DoesNotExist:
        messages.error(
            request,
            'Không tìm thấy thuốc trong kho.'
        )

    return redirect(
        'medical:detail',
        pk=pk
    )


@login_required(login_url='accounts:login')
@require_POST
def dich_vu_add_view(request, pk):
    """Thêm dịch vụ khám vào bệnh án."""
    benh_an = get_object_or_404(
        BenhAn.objects.select_related('lich_hen'),
        pk=pk,
    )

    if not _can_manage_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền thêm dịch vụ.'
        )

    form = ChiTietDichVuForm(request.POST)

    if form.is_valid():
        chi_tiet = form.save(commit=False)
        chi_tiet.benh_an = benh_an

        # Lưu đơn giá tại thời điểm sử dụng dịch vụ.
        chi_tiet.don_gia_ap_dung = chi_tiet.dich_vu.don_gia

        chi_tiet.save()

        messages.success(
            request,
            'Thêm dịch vụ vào bệnh án thành công.'
        )
    else:
        messages.error(
            request,
            'Thông tin dịch vụ chưa hợp lệ. Vui lòng kiểm tra lại.'
        )

    return redirect(
        'medical:detail',
        pk=pk
    )
