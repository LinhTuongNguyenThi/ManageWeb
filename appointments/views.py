
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Profile, BacSi, LeTan
from .models import LichHen
from .forms import LichHenForm, LichHenDuyetForm


def _get_role(user):
    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role
    except ObjectDoesNotExist:
        return None


def _is_pet_owner(user, appointment):
    try:
        profile = appointment.thu_cung.chu_nuoi.profile
        return profile.user_id == user.id
    except (ObjectDoesNotExist, AttributeError):
        return False


def _can_view_appointment(user, appointment):
    role = _get_role(user)

    if role in ['ADMIN', 'RECEPTIONIST']:
        return True

    if role == 'CUSTOMER':
        return _is_pet_owner(user, appointment)

    if role == 'DOCTOR':
        if not appointment.bac_si:
            return False

        try:
            return appointment.bac_si.profile.user_id == user.id
        except ObjectDoesNotExist:
            return False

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
    role = _get_role(request.user)

    if not role:
        return HttpResponseForbidden(
            'Bạn không có quyền xem lịch hẹn.'
        )

    appointments = _appointment_queryset(request.user)

    status = request.GET.get('status', '').strip()
    keyword = request.GET.get('q', '').strip()

    if status in dict(LichHen.TRANG_THAI_CHOICES):
        appointments = appointments.filter(
            trang_thai=status
        )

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
            'role': role,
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
        manage_form = LichHenDuyetForm(
            instance=appointment
        )

    medical_record = getattr(
        appointment,
        'benh_an',
        None
    )

    can_cancel = (
        appointment.trang_thai == 'CHO_XAC_NHAN'
        and (
            role in ['ADMIN', 'RECEPTIONIST']
            or (
                role == 'CUSTOMER'
                and _is_pet_owner(request.user, appointment)
            )
        )
    )

    return render(
        request,
        'appointments/appointment_detail.html',
        {
            'appointment': appointment,
            'role': role,
            'manage_form': manage_form,
            'medical_record': medical_record,
            'can_cancel': can_cancel,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def lich_hen_manage_view(request, pk):
    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST']:
        return HttpResponseForbidden(
            'Chỉ quản trị viên hoặc lễ tân mới được quản lý lịch hẹn.'
        )

    with transaction.atomic():

        appointment = get_object_or_404(
            LichHen.objects.select_for_update(),
            pk=pk
        )

        if appointment.trang_thai in ['DA_HUY', 'HOAN_THANH']:
            messages.error(
                request,
                'Không thể chỉnh sửa lịch hẹn đã hủy hoặc hoàn thành.'
            )
            return redirect(
                'appointments:detail',
                pk=pk
            )

        form = LichHenDuyetForm(
            request.POST,
            instance=appointment
        )

        if not form.is_valid():
            messages.error(
                request,
                'Thông tin cập nhật không hợp lệ. Vui lòng kiểm tra lại.'
            )
            return redirect(
                'appointments:detail',
                pk=pk
            )

        doctor = form.cleaned_data['bac_si']
        new_status = form.cleaned_data['trang_thai']

        if new_status == 'HOAN_THANH':
            if appointment.ngay_gio_hen > timezone.now():
                messages.error(
                    request,
                    'Chưa thể hoàn thành lịch hẹn trong tương lai.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

            if appointment.trang_thai != 'DA_XAC_NHAN':
                messages.error(
                    request,
                    'Chỉ có thể hoàn thành lịch hẹn đã được xác nhận.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

        if doctor and new_status == 'DA_XAC_NHAN':
            try:
                doctor = BacSi.objects.select_for_update().select_related(
                    'profile',
                    'profile__user'
                ).get(pk=doctor.pk)
            except BacSi.DoesNotExist:
                messages.error(
                    request,
                    'Bác sĩ được chọn không còn tồn tại.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

            if (
                doctor.is_archived
                or doctor.profile.is_archived
                or not doctor.profile.user.is_active
            ):
                messages.error(
                    request,
                    'Không thể phân công bác sĩ đã lưu trữ hoặc ngừng hoạt động.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

            conflict = LichHen.objects.filter(
                bac_si=doctor,
                ngay_gio_hen=appointment.ngay_gio_hen,
                trang_thai='DA_XAC_NHAN'
            ).exclude(
                pk=pk
            ).exists()

            if conflict:
                messages.error(
                    request,
                    'Bác sĩ đã có lịch được xác nhận vào thời điểm này.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

        updated = form.save(commit=False)

        if role == 'RECEPTIONIST':
            try:
                receptionist = request.user.profile.le_tan
            except ObjectDoesNotExist:
                messages.error(
                    request,
                    'Tài khoản chưa có hồ sơ lễ tân.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

            if receptionist.is_archived:
                messages.error(
                    request,
                    'Hồ sơ lễ tân đã được lưu trữ.'
                )
                return redirect(
                    'appointments:detail',
                    pk=pk
                )

            updated.le_tan = receptionist

        updated.save()

    messages.success(
        request,
        'Cập nhật lịch hẹn thành công!'
    )

    return redirect(
        'appointments:detail',
        pk=pk
    )


@login_required(login_url='accounts:login')
@require_POST
def lich_hen_cancel_view(request, pk):
    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST', 'CUSTOMER']:
        return HttpResponseForbidden(
            'Bạn không có quyền hủy lịch hẹn.'
        )

    with transaction.atomic():

        appointment = get_object_or_404(
            LichHen.objects.select_for_update().select_related(
                'thu_cung',
                'thu_cung__chu_nuoi',
            ),
            pk=pk
        )

        if role == 'CUSTOMER' and not _is_pet_owner(
            request.user,
            appointment
        ):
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

        appointment.save(
            update_fields=['trang_thai']
        )

    messages.success(
        request,
        'Hủy lịch hẹn thành công!'
    )

    return redirect('appointments:list')
