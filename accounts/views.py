import secrets
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
from django.db import models, transaction, IntegrityError
from django.db.models.functions import Lower, Trim
from django.http import HttpResponseForbidden
from django.utils import timezone
from django.views.decorators.http import require_POST

from pets.models import ChuNuoi

from .forms import (
    RegisterForm,
    DoctorCreateForm,
    DoctorUpdateForm,
    ReceptionistCreateForm,
    ReceptionistUpdateForm,
)

from .models import Profile, BacSi, LeTan, OTPChallenge
from django.contrib.auth.views import PasswordChangeView, PasswordChangeDoneView
from django.urls import reverse_lazy



def register_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)

        if form.is_valid():
            data = form.cleaned_data
            now = timezone.now()

            # Giới hạn gửi lại OTP: 60 giây/email
            recent_request = OTPChallenge.objects.filter(
                email__iexact=data['email'],
                created_at__gte=now - timedelta(seconds=60)
            ).exists()

            if recent_request:
                messages.error(
                    request,
                    'Vui lòng chờ 60 giây trước khi yêu cầu mã OTP mới.'
                )
                return render(
                    request,
                    'accounts/register.html',
                    {'form': form}
                )

            # Tạo OTP gồm 6 chữ số
            otp = f'{secrets.randbelow(1000000):06d}'

            challenge = OTPChallenge.objects.create(
                first_name=data['first_name'],
                email=data['email'],
                phone=data['phone'],
                dia_chi=data['dia_chi'],
                username=data['username'],
                password_hash=make_password(data['password1']),
                otp_hash=make_password(otp),
                expires_at=now + timedelta(minutes=5)
            )

            try:
                send_mail(
                    subject='Mã xác minh đăng ký VetClinic',
                    message=(
                        f'Xin chào {data["first_name"]},\n\n'
                        f'Mã OTP đăng ký tài khoản VetClinic của bạn là: '
                        f'{otp}\n\n'
                        'Mã có hiệu lực trong 5 phút.\n'
                        'Không chia sẻ mã này với người khác.'
                    ),
                    from_email=None,
                    recipient_list=[data['email']],
                    fail_silently=False,
                )

            except Exception:
                challenge.delete()

                messages.error(
                    request,
                    'Không thể gửi email xác minh. '
                    'Vui lòng thử lại sau.'
                )

                return render(
                    request,
                    'accounts/register.html',
                    {'form': form}
                )

            request.session['pending_otp_challenge_id'] = challenge.pk

            messages.success(
                request,
                'Mã OTP đã được gửi đến email của bạn.'
            )

            return redirect('accounts:verify_otp')

    else:
        form = RegisterForm()

    return render(
        request,
        'accounts/register.html',
        {'form': form}
    )





def verify_otp_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    challenge_id = request.session.get(
        'pending_otp_challenge_id'
    )

    if not challenge_id:
        messages.error(
            request,
            'Không tìm thấy yêu cầu xác minh. '
            'Vui lòng đăng ký lại.'
        )
        return redirect('accounts:register')

    if request.method == 'POST':

        otp = request.POST.get('otp', '').strip()

        try:
            with transaction.atomic():

                challenge = OTPChallenge.objects.select_for_update().get(
                    pk=challenge_id,
                    is_used=False
                )

                now = timezone.now()

                if now >= challenge.expires_at:
                    challenge.is_used = True
                    challenge.save(update_fields=['is_used'])

                    messages.error(
                        request,
                        'Mã OTP đã hết hạn. Vui lòng đăng ký lại.'
                    )

                    request.session.pop(
                        'pending_otp_challenge_id',
                        None
                    )

                    return redirect('accounts:register')

                if challenge.attempts >= 5:
                    challenge.is_used = True
                    challenge.save(update_fields=['is_used'])

                    messages.error(
                        request,
                        'Bạn đã nhập sai quá số lần cho phép. '
                        'Vui lòng đăng ký lại.'
                    )

                    request.session.pop(
                        'pending_otp_challenge_id',
                        None
                    )

                    return redirect('accounts:register')

                if not check_password(otp, challenge.otp_hash):
                    challenge.attempts += 1

                    if challenge.attempts >= 5:
                        challenge.is_used = True

                    challenge.save(
                        update_fields=['attempts', 'is_used']
                    )

                    messages.error(
                        request,
                        'Mã OTP không chính xác. '
                        'Bạn còn '
                        f'{5 - challenge.attempts} lần thử.'
                    )

                    return render(
                        request,
                        'accounts/verify_otp.html',
                        {'email': challenge.email}
                    )

                # Đối chiếu email và số điện thoại
                email = challenge.email.strip().lower()
                phone = challenge.phone.strip()

                email_owners = list(
                    ChuNuoi.objects.annotate(
                        normalized_email=Lower(Trim('email'))
                    ).filter(
                        normalized_email=email
                    )[:2]
                )

                phone_owners = list(
                    ChuNuoi.objects.filter(
                        so_dien_thoai=phone
                    )[:2]
                )

                owner = None

                # Không có thông tin nào trùng:
                # Có thể tạo chủ nuôi mới.
                if not email_owners and not phone_owners:
                    owner_action = 'create'

                # Email và số điện thoại cùng khớp
                # một hồ sơ chưa liên kết.
                elif (
                    len(email_owners) == 1
                    and len(phone_owners) == 1
                    and email_owners[0].pk == phone_owners[0].pk
                    and email_owners[0].profile_id is None
                    and not email_owners[0].is_archived
                ):
                    owner = email_owners[0]
                    owner_action = 'link'

                else:
                    # Trường hợp trùng một phần,
                    # trùng hai hồ sơ khác nhau hoặc đã liên kết.
                    challenge.is_used = True
                    challenge.save(update_fields=['is_used'])

                    request.session.pop(
                        'pending_otp_challenge_id',
                        None
                    )

                    messages.error(
                        request,
                        'Thông tin email hoặc số điện thoại '
                        'cần được nhân viên VetClinic xác minh. '
                        'Vui lòng liên hệ phòng khám.'
                    )

                    return redirect('accounts:register')

                # Tạo tài khoản sau khi OTP hợp lệ
                user = User.objects.create_user(
                    username=challenge.username,
                    email=challenge.email,
                    password=None,
                    first_name=challenge.first_name
                )

                user.password = challenge.password_hash
                user.save(update_fields=['password'])

                # Profile được tạo tự động qua signal.
                profile = user.profile
                profile.role = 'CUSTOMER'
                profile.save(update_fields=['role'])

                if owner_action == 'link':
                    owner.profile = profile
                    owner.save(update_fields=['profile'])

                else:
                    ChuNuoi.objects.create(
                        profile=profile,
                        ho_ten=challenge.first_name,
                        so_dien_thoai=phone,
                        email=email,
                        dia_chi=challenge.dia_chi
                    )

                challenge.is_used = True
                challenge.save(update_fields=['is_used'])

            request.session.pop(
                'pending_otp_challenge_id',
                None
            )

            login(request, user)

            messages.success(
                request,
                'Xác minh thành công! '
                'Tài khoản VetClinic đã được tạo.'
            )

            return redirect('home')

        except OTPChallenge.DoesNotExist:
            request.session.pop(
                'pending_otp_challenge_id',
                None
            )

            messages.error(
                request,
                'Yêu cầu xác minh không còn hợp lệ. '
                'Vui lòng đăng ký lại.'
            )

            return redirect('accounts:register')

        except IntegrityError:
            messages.error(
                request,
                'Thông tin đăng ký vừa phát sinh trùng lặp. '
                'Vui lòng kiểm tra lại hoặc liên hệ phòng khám.'
            )

            request.session.pop(
                'pending_otp_challenge_id',
                None
            )

            return redirect('accounts:register')

    challenge = get_object_or_404(
        OTPChallenge,
        pk=challenge_id,
        is_used=False
    )

    if (
        timezone.now() >= challenge.expires_at
        or challenge.attempts >= 5
    ):
        challenge.is_used = True
        challenge.save(update_fields=['is_used'])

        request.session.pop(
            'pending_otp_challenge_id',
            None
        )

        messages.error(
            request,
            'Mã OTP đã hết hạn hoặc vượt quá số lần nhập sai. '
            'Vui lòng đăng ký lại.'
        )

        return redirect('accounts:register')

    return render(
        request,
        'accounts/verify_otp.html',
        {'email': challenge.email}
    )





def login_view(request):

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():
            user = form.get_user()
            login(request, user)

            messages.success(
                request,
                'Đăng nhập thành công!'
            )

            return redirect('home')

    else:
        form = AuthenticationForm()

    form.fields['username'].widget.attrs.update({
        'placeholder': 'Tên đăng nhập',
        'autocomplete': 'username',
    })

    form.fields['password'].widget.attrs.update({
        'placeholder': 'Mật khẩu',
        'autocomplete': 'current-password',
    })

    return render(
        request,
        'accounts/login.html',
        {'form': form}
    )

def logout_view(request):

    if request.method == 'POST':
        logout(request)
        messages.success(request, 'Đăng xuất thành công!')
        return redirect('home')

    return redirect('home')


def is_admin(user):
    return (
        user.is_authenticated
        and hasattr(user, 'profile')
        and user.profile.role == 'ADMIN'
    )





@login_required(login_url='accounts:login')
def doctor_create_view(request):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền tạo tài khoản bác sĩ.'
        )

    if request.method == 'POST':
        form = DoctorCreateForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():

                    # 1. Tạo tài khoản đăng nhập
                    user = User.objects.create_user(
                        username=form.cleaned_data['username'],
                        email=form.cleaned_data['email'],
                        password=form.cleaned_data['password1'],
                        first_name=form.cleaned_data['ho_ten'],
                    )

                    # 2. Lấy hồ sơ đã tồn tại hoặc tạo mới
                    profile, created = Profile.objects.get_or_create(
                        user=user,
                        defaults={
                            'role': 'DOCTOR',
                        }
                    )

                    # Đảm bảo tài khoản có vai trò bác sĩ
                    if profile.role != 'DOCTOR':
                        profile.role = 'DOCTOR'
                        profile.save(update_fields=['role'])

                    # 3. Tạo thông tin bác sĩ
                    BacSi.objects.create(
                        profile=profile,
                        ho_ten=form.cleaned_data['ho_ten'],
                        so_dien_thoai=form.cleaned_data['so_dien_thoai'],
                        email=form.cleaned_data['email'],
                        chuyen_khoa=form.cleaned_data['chuyen_khoa'],
                        bang_cap=form.cleaned_data['bang_cap'],
                    )

                messages.success(
                    request,
                    'Thêm bác sĩ thành công!'
                )

                return redirect('accounts:doctor_list')

            except Exception as error:
                messages.error(
                    request,
                    'Không thể tạo bác sĩ. Vui lòng kiểm tra lại thông tin.'
                )

    else:
        form = DoctorCreateForm()

    return render(
        request,
        'doctors/doctor_form.html',
        {
            'form': form,
            'page_title': 'Thêm bác sĩ',
        }
    )




@login_required(login_url='accounts:login')
def doctor_list_view(request):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý bác sĩ.'
        )

    doctors = BacSi.objects.filter(
        is_archived=False,
        profile__is_archived=False
    ).select_related(
        'profile',
        'profile__user'
    ).order_by(
        'ma_bac_si'
    )

    return render(
        request,
        'doctors/doctor_list.html',
        {
            'doctors': doctors,
        }
    )

@login_required(login_url='accounts:login')
def doctor_edit_view(request, pk):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền chỉnh sửa thông tin bác sĩ.'
        )

    doctor = get_object_or_404(
        BacSi.objects.select_related(
            'profile',
            'profile__user'
        ),
        pk=pk,
        is_archived=False,
        profile__is_archived=False
    )

    if request.method == 'POST':
        form = DoctorUpdateForm(
            request.POST,
            instance=doctor
        )

        if form.is_valid():
            with transaction.atomic():

                # 1. Cập nhật thông tin bác sĩ
                doctor = form.save()

                # 2. Đồng bộ thông tin tài khoản User
                user = doctor.profile.user
                user.first_name = doctor.ho_ten
                user.email = doctor.email
                user.save(
                    update_fields=['first_name', 'email']
                )

            messages.success(
                request,
                'Cập nhật thông tin bác sĩ thành công!'
            )

            return redirect('accounts:doctor_list')

    else:
        form = DoctorUpdateForm(instance=doctor)

    return render(
        request,
        'doctors/doctor_form.html',
        {
            'form': form,
            'page_title': 'Chỉnh sửa thông tin bác sĩ',
            'doctor': doctor,
        }
    )


@login_required(login_url='accounts:login')
def receptionist_list_view(request):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý lễ tân.'
        )

    receptionists = LeTan.objects.filter(
        is_archived=False,
        profile__is_archived=False
    ).select_related(
        'profile',
        'profile__user'
    ).order_by(
        'ma_le_tan'
    )

    return render(
        request,
        'receptionists/receptionist_list.html',
        {
            'receptionists': receptionists,
        }
    )



@login_required(login_url='accounts:login')
def receptionist_create_view(request):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền tạo tài khoản lễ tân.'
        )

    if request.method == 'POST':
        form = ReceptionistCreateForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():

                    # 1. Tạo tài khoản đăng nhập
                    user = User.objects.create_user(
                        username=form.cleaned_data['username'],
                        email=form.cleaned_data['email'],
                        password=form.cleaned_data['password1'],
                        first_name=form.cleaned_data['ho_ten'],
                    )

                    # 2. Lấy Profile đã tồn tại hoặc tạo mới
                    profile, created = Profile.objects.get_or_create(
                        user=user,
                        defaults={
                            'role': 'RECEPTIONIST',
                        }
                    )

                    # 3. Đảm bảo vai trò là lễ tân
                    if profile.role != 'RECEPTIONIST':
                        profile.role = 'RECEPTIONIST'
                        profile.save(update_fields=['role'])

                    # 4. Tạo thông tin lễ tân
                    LeTan.objects.create(
                        profile=profile,
                        ho_ten=form.cleaned_data['ho_ten'],
                        so_dien_thoai=form.cleaned_data['so_dien_thoai'],
                        email=form.cleaned_data['email'],
                        ca_truc=form.cleaned_data['ca_truc'],
                    )

                messages.success(
                    request,
                    'Thêm lễ tân thành công!'
                )

                return redirect('accounts:receptionist_list')

            except Exception:
                messages.error(
                    request,
                    'Không thể tạo lễ tân. Vui lòng kiểm tra lại thông tin.'
                )

    else:
        form = ReceptionistCreateForm()

    return render(
        request,
        'receptionists/receptionist_form.html',
        {
            'form': form,
            'page_title': 'Thêm lễ tân',
        }
    )





@login_required(login_url='accounts:login')
def receptionist_edit_view(request, pk):

    if not is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền chỉnh sửa thông tin lễ tân.'
        )

    receptionist = get_object_or_404(
        LeTan.objects.select_related(
            'profile',
            'profile__user'
        ),
        pk=pk,
        is_archived=False,
        profile__is_archived=False
    )

    if request.method == 'POST':
        form = ReceptionistUpdateForm(
            request.POST,
            instance=receptionist
        )

        if form.is_valid():
            with transaction.atomic():

                # 1. Cập nhật thông tin lễ tân
                receptionist = form.save()

                # 2. Đồng bộ thông tin tài khoản User
                user = receptionist.profile.user
                user.first_name = receptionist.ho_ten
                user.email = receptionist.email
                user.save(
                    update_fields=['first_name', 'email']
                )

            messages.success(
                request,
                'Cập nhật thông tin lễ tân thành công!'
            )

            return redirect('accounts:receptionist_list')

    else:
        form = ReceptionistUpdateForm(instance=receptionist)

    return render(
        request,
        'receptionists/receptionist_form.html',
        {
            'form': form,
            'page_title': 'Chỉnh sửa thông tin lễ tân',
            'receptionist': receptionist,
        }
    )





@login_required(login_url='accounts:login')
@user_passes_test(is_admin, login_url='accounts:login')
def user_list_view(request):
    users = User.objects.select_related('profile').order_by('id')

    # Tìm kiếm tài khoản
    keyword = request.GET.get('q', '').strip()

    if keyword:
        users = users.filter(
            models.Q(username__icontains=keyword)
            | models.Q(first_name__icontains=keyword)
            | models.Q(email__icontains=keyword)
        )

    # Lọc theo vai trò
    role = request.GET.get('role', '').strip()

    valid_roles = ['ADMIN', 'RECEPTIONIST', 'DOCTOR', 'CUSTOMER']

    if role in valid_roles:
        users = users.filter(profile__role=role)

    # Lọc theo trạng thái
    status = request.GET.get('status', '').strip()

    if status == 'active':
        users = users.filter(is_active=True)
    elif status == 'locked':
        users = users.filter(is_active=False)
    elif status == 'archived':
        users = users.filter(profile__is_archived=True)

    return render(
        request,
        'accounts/user_list.html',
        {
            'users': users,
            'keyword': keyword,
            'selected_role': role,
            'selected_status': status,
        }
    )



@login_required(login_url='accounts:login')
@user_passes_test(is_admin, login_url='accounts:login')
@require_POST
def user_lock_view(request, pk):
    user = get_object_or_404(User, pk=pk)

    # Không cho phép khóa tài khoản đang đăng nhập
    if user.pk == request.user.pk:
        messages.error(request, 'Bạn không thể khóa tài khoản đang sử dụng.')
        return redirect('accounts:user_list')

    # Không cho phép khóa tài khoản superuser
    if user.is_superuser:
        messages.error(request, 'Không thể khóa tài khoản quản trị hệ thống.')
        return redirect('accounts:user_list')

    profile = getattr(user, 'profile', None)

    # Không thao tác với tài khoản đã lưu trữ
    if profile and profile.is_archived:
        messages.error(request, 'Tài khoản đã lưu trữ. Hãy xử lý tại Kho lưu trữ.')
        return redirect('accounts:user_list')

    user.is_active = False
    user.save(update_fields=['is_active'])

    messages.success(
        request,
        f'Đã khóa tài khoản {user.username}.'
    )

    return redirect('accounts:user_list')


@login_required(login_url='accounts:login')
@user_passes_test(is_admin, login_url='accounts:login')
@require_POST
def user_unlock_view(request, pk):
    user = get_object_or_404(User, pk=pk)

    # Không cho phép mở khóa tài khoản superuser tại đây
    if user.is_superuser:
        messages.error(request, 'Không thể thay đổi trạng thái tài khoản quản trị hệ thống.')
        return redirect('accounts:user_list')

    profile = getattr(user, 'profile', None)

    # Không thao tác với tài khoản đã lưu trữ
    if profile and profile.is_archived:
        messages.error(request, 'Tài khoản đã lưu trữ. Hãy xử lý tại Kho lưu trữ.')
        return redirect('accounts:user_list')

    user.is_active = True
    user.save(update_fields=['is_active'])

    messages.success(
        request,
        f'Đã mở khóa tài khoản {user.username}.'
    )

    return redirect('accounts:user_list')


# =====================================================
# ĐỔI MẬT KHẨU
# =====================================================

@login_required(login_url='accounts:login')
def password_change_view(request):
    view = PasswordChangeView.as_view(
        template_name='accounts/password_change.html',
        success_url=reverse_lazy('accounts:password_change_done'),
        extra_context={
            'page_title': 'Đổi mật khẩu',
        }
    )
    return view(request)


@login_required(login_url='accounts:login')
def password_change_done_view(request):
    view = PasswordChangeDoneView.as_view(
        template_name='accounts/password_change_done.html',
        extra_context={
            'page_title': 'Đổi mật khẩu thành công',
        }
    )
    return view(request)