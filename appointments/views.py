
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Profile,  LeTan
from .models import LichHen
from .forms import LichHenForm, LichHenDuyetForm


def _get_role(user):
    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role
    except Profile.DoesNotExist:
        return None


def _can_view_appointment(user, appointment):
    role = _get_role(user)

    if role in ['ADMIN', 'RECEPTIONIST']:
        return True

    if role == 'CUSTOMER':
        return appointment.thu_cung.chu_nuoi.profile.user_id == user.id

    if role == 'DOCTOR':
        return (
            appointment.bac_si is not None
            and appointment.bac_si.profile.user_id == user.id
        )

    return False


def _appointment_queryset(user):
    role = _get_role(user)

    queryset = LichHen.objects.select_related(
        'thu_cung',
        'thu_cung__chu_nuoi',
        'bac_si',
        'le_tan',
    )

    if role in ['ADMIN', 'RECEPTIONIST']:
        return queryset

    if role == 'CUSTOMER':
        return queryset.filter(
            thu_cung__chu_nuoi__profile__user=user
        )

    if role == 'DOCTOR':
        return queryset.filter(
            bac_si__profile__user=user
        )

    return queryset.none()


@login_required(login_url='accounts:login')
def lich_hen_list_view(request):
    if not _get_role(request.user):
        return HttpResponseForbidden('Bạn không có quyền xem lịch hẹn.')

    appointments = _appointment_queryset(request.user)

    status = request.GET.get('status', '').strip()
    keyword = request.GET.get('q', '').strip()

    if status in dict(LichHen.TRANG_THAI_CHOICES):
        appointments = appointments.filter(trang_thai=status)

    if keyword:
        appointments = appointments.filter(
            Q(thu_cung__ten_thu_cung__icontains=keyword)
            | Q(thu_cung__chu_nuoi__ho_ten__icontains=keyword)
            | Q(ly_do_kham__icontains=keyword)
        )

    return render(
        request,
        'appointments/appointment_list.html',
        {
            'appointments': appointments,
            'status_choices': LichHen.TRANG_THAI_CHOICES,
            'selected_status': status,
            'keyword': keyword,
            'role': _get_role(request.user),
        }
    )


@login_required(login_url='accounts:login')
def lich_hen_create_view(request):
    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST', 'CUSTOMER']:
        return HttpResponseForbidden(
            'Bạn không có quyền tạo lịch hẹn.'
        )

    if request.method == 'POST':
        form = LichHenForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.trang_thai = 'CHO_XAC_NHAN'

            appointment.save()

            messages.success(
                request,
                'Tạo lịch hẹn thành công!'
            )

            return redirect(
                'appointments:detail',
                pk=appointment.pk
            )
    else:
        form = LichHenForm(user=request.user)

    return render(
        request,
        'appointments/appointment_form.html',
        {
            'form': form,
            'role': role,
        }
    )



@login_required(login_url='accounts:login')
def lich_hen_detail_view(request, pk):
    appointment = get_object_or_404(
        LichHen.objects.select_related(
            'thu_cung',
            'thu_cung__chu_nuoi',
            'bac_si',
            'le_tan',
        ),
        pk=pk
    )

    if not _can_view_appointment(request.user, appointment):
        return HttpResponseForbidden(
            'Bạn không có quyền xem lịch hẹn này.'
        )

    role = _get_role(request.user)

    manage_form = None
    if role in ['ADMIN', 'RECEPTIONIST']:
        manage_form = LichHenDuyetForm(instance=appointment)

    # Kiểm tra lịch hẹn đã có bệnh án hay chưa
    medical_record = getattr(appointment, 'benh_an', None)

    return render(request, 'appointments/appointment_detail.html', {
        'appointment': appointment,
        'role': role,
        'manage_form': manage_form,
        'medical_record': medical_record,
    })



@login_required(login_url='accounts:login')
@require_POST
def lich_hen_manage_view(request, pk):
    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST']:
        return HttpResponseForbidden(
            'Chỉ quản trị viên hoặc lễ tân mới được quản lý lịch hẹn.'
        )

    appointment = get_object_or_404(
        LichHen.objects.select_related('bac_si'),
        pk=pk
    )

    if appointment.trang_thai in ['DA_HUY', 'HOAN_THANH']:
        messages.error(
            request,
            'Không thể chỉnh sửa lịch hẹn đã hủy hoặc hoàn thành.'
        )
        return redirect('appointments:detail', pk=appointment.pk)

    form = LichHenDuyetForm(
        request.POST,
        instance=appointment
    )

    if not form.is_valid():
        messages.error(
            request,
            'Thông tin cập nhật không hợp lệ. Vui lòng kiểm tra lại.'
        )
        return redirect('appointments:detail', pk=appointment.pk)

    doctor = form.cleaned_data['bac_si']
    new_status = form.cleaned_data['trang_thai']

    if new_status == 'DA_XAC_NHAN' and not doctor:
        messages.error(
            request,
            'Cần phân công bác sĩ trước khi xác nhận lịch hẹn.'
        )
        return redirect('appointments:detail', pk=appointment.pk)

    if new_status == 'HOAN_THANH':
        if appointment.ngay_gio_hen > timezone.now():
            messages.error(
                request,
                'Chưa thể hoàn thành lịch hẹn trong tương lai.'
            )
            return redirect('appointments:detail', pk=appointment.pk)

        if appointment.trang_thai != 'DA_XAC_NHAN':
            messages.error(
                request,
                'Chỉ có thể hoàn thành lịch hẹn đã được xác nhận.'
            )
            return redirect('appointments:detail', pk=appointment.pk)

    if doctor and new_status == 'DA_XAC_NHAN':
        conflict = LichHen.objects.filter(
            bac_si=doctor,
            ngay_gio_hen=appointment.ngay_gio_hen,
            trang_thai='DA_XAC_NHAN',
        ).exclude(pk=appointment.pk).exists()

        if conflict:
            messages.error(
                request,
                'Bác sĩ đã có lịch được xác nhận vào thời điểm này.'
            )
            return redirect('appointments:detail', pk=appointment.pk)

    try:
        with transaction.atomic():
            updated = form.save(commit=False)

            if role == 'RECEPTIONIST':
                try:
                    receptionist = request.user.profile.le_tan
                except LeTan.DoesNotExist:
                    messages.error(
                        request,
                        'Tài khoản chưa có hồ sơ lễ tân.'
                    )
                    return redirect(
                        'appointments:detail',
                        pk=appointment.pk
                    )

                if receptionist.is_archived:
                    messages.error(
                        request,
                        'Hồ sơ lễ tân đã được lưu trữ.'
                    )
                    return redirect(
                        'appointments:detail',
                        pk=appointment.pk
                    )

                updated.le_tan = receptionist

            updated.save()

    except Exception:
        messages.error(
            request,
            'Đã xảy ra lỗi khi cập nhật lịch hẹn.'
        )
        return redirect('appointments:detail', pk=appointment.pk)

    messages.success(
        request,
        'Cập nhật lịch hẹn thành công!'
    )

    return redirect('appointments:detail', pk=appointment.pk)

@login_required(login_url='accounts:login')
@require_POST
def lich_hen_cancel_view(request, pk):
    appointment = get_object_or_404(
        LichHen.objects.select_related(
            'thu_cung',
            'thu_cung__chu_nuoi',
        ),
        pk=pk
    )

    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST', 'CUSTOMER']:
        return HttpResponseForbidden(
            'Bạn không có quyền hủy lịch hẹn.'
        )

    if role == 'CUSTOMER':
        if appointment.thu_cung.chu_nuoi.profile.user_id != request.user.id:
            return HttpResponseForbidden(
                'Bạn không có quyền hủy lịch hẹn này.'
            )

    if appointment.trang_thai != 'CHO_XAC_NHAN':
        messages.error(
            request,
            'Chỉ có thể hủy lịch hẹn đang chờ xác nhận.'
        )
        return redirect(
            'appointments:detail',
            pk=appointment.pk
        )

    appointment.trang_thai = 'DA_HUY'
    appointment.save(update_fields=['trang_thai'])

    messages.success(
        request,
        'Hủy lịch hẹn thành công!'
    )

    return redirect('appointments:list')
