
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Profile, BacSi, LeTan
from pets.models import ChuNuoi, ThuCung

from .models import ArchiveLog
from .services import restore_object, archive_object


ARCHIVABLE_MODELS = [
    Profile,
    BacSi,
    LeTan,
    ChuNuoi,
    ThuCung,
]


def _is_admin(user):
    if not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    try:
        return user.profile.role == 'ADMIN'
    except Profile.DoesNotExist:
        return False


def _get_archived_items():
    archived_items = []

    for model in ARCHIVABLE_MODELS:
        content_type = ContentType.objects.get_for_model(model)

        objects = model.objects.filter(
            is_archived=True
        )

        for obj in objects:
            archived_items.append({
                'object': obj,
                'content_type_id': content_type.id,
                'object_id': obj.pk,
                'model_name': model._meta.verbose_name,
                'archived_at': obj.archived_at,
            })

    archived_items.sort(
        key=lambda item: item['archived_at'],
        reverse=True
    )

    return archived_items


@login_required(login_url='accounts:login')
def archive_list_view(request):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền truy cập kho lưu trữ.'
        )

    archived_items = _get_archived_items()

    return render(
        request,
        'archive/archive_list.html',
        {
            'archived_items': archived_items,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def archive_restore_view(request, content_type_id, object_id):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền khôi phục dữ liệu.'
        )

    content_type = get_object_or_404(
        ContentType,
        pk=content_type_id
    )

    model = content_type.model_class()

    if model not in ARCHIVABLE_MODELS:
        return HttpResponseForbidden(
            'Loại dữ liệu này không được phép khôi phục.'
        )

    obj = get_object_or_404(
        model,
        pk=object_id
    )

    reason = request.POST.get('reason', '').strip()

    try:
        restore_object(
            obj=obj,
            performed_by=request.user,
            reason=reason
        )

        messages.success(
            request,
            'Khôi phục dữ liệu thành công!'
        )

    except ValidationError as error:
        messages.error(
            request,
            'Không thể khôi phục: ' + ' '.join(error.messages)
        )

    return redirect('archive:list')



@login_required(login_url='accounts:login')
def archive_manage_pets_view(request):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý lưu trữ.'
        )

    pets = ThuCung.objects.filter(
        is_archived=False,
        chu_nuoi__is_archived=False
    ).select_related(
        'chu_nuoi'
    ).order_by(
        'ma_thu_cung'
    )

    return render(
        request,
        'archive/archive_manage_pets.html',
        {
            'pets': pets,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def archive_pet_view(request, pk):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền lưu trữ thú cưng.'
        )

    pet = get_object_or_404(
        ThuCung,
        pk=pk,
        is_archived=False
    )

    reason = request.POST.get('reason', '').strip()

    try:

        archive_object(
            obj=pet,
            performed_by=request.user,
            reason=reason
        )

        messages.success(
            request,
            f'Đã lưu trữ thú cưng {pet.ten_thu_cung} thành công!'
        )

    except ValidationError as error:
        messages.error(
            request,
            'Không thể lưu trữ: ' + ' '.join(error.messages)
        )

    return redirect('archive:manage_pets')



@login_required(login_url='accounts:login')
def archive_manage_owners_view(request):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý lưu trữ.'
        )

    owners = ChuNuoi.objects.filter(
        is_archived=False
    ).order_by(
        'ma_chu_nuoi'
    )

    return render(
        request,
        'archive/archive_manage_owners.html',
        {
            'owners': owners,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def archive_owner_view(request, pk):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền lưu trữ hồ sơ chủ nuôi.'
        )

    owner = get_object_or_404(
        ChuNuoi,
        pk=pk,
        is_archived=False
    )

    # Không lưu trữ chủ nuôi nếu vẫn còn thú cưng hoạt động
    active_pets = owner.thu_cungs.filter(
        is_archived=False
    )

    if active_pets.exists():
        messages.error(
            request,
            'Không thể lưu trữ hồ sơ chủ nuôi vì vẫn còn thú cưng đang hoạt động. '
            'Vui lòng lưu trữ các thú cưng trước.'
        )

        return redirect('archive:manage_owners')

    reason = request.POST.get('reason', '').strip()

    try:
        archive_object(
            obj=owner,
            performed_by=request.user,
            reason=reason
        )

        messages.success(
            request,
            f'Đã lưu trữ hồ sơ chủ nuôi {owner.ho_ten} thành công!'
        )

    except ValidationError as error:
        messages.error(
            request,
            'Không thể lưu trữ: ' + ' '.join(error.messages)
        )

    return redirect('archive:manage_owners')


# =====================================================
# QUẢN LÝ BÁC SĨ
# =====================================================

@login_required(login_url='accounts:login')
def archive_manage_doctors_view(request):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý lưu trữ.'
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
        'archive/archive_manage_doctors.html',
        {
            'doctors': doctors,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def archive_doctor_view(request, pk):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền lưu trữ bác sĩ.'
        )

    doctor = get_object_or_404(
        BacSi,
        pk=pk,
        is_archived=False,
        profile__is_archived=False
    )

    reason = request.POST.get('reason', '').strip()

    try:
        archive_object(
            obj=doctor,
            performed_by=request.user,
            reason=reason
        )

        messages.success(
            request,
            f'Đã lưu trữ bác sĩ {doctor.ho_ten} thành công!'
        )

    except ValidationError as error:
        messages.error(
            request,
            'Không thể lưu trữ: ' + ' '.join(error.messages)
        )

    return redirect('archive:manage_doctors')


# =====================================================
# QUẢN LÝ LỄ TÂN
# =====================================================

@login_required(login_url='accounts:login')
def archive_manage_receptionists_view(request):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền quản lý lưu trữ.'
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
        'archive/archive_manage_receptionists.html',
        {
            'receptionists': receptionists,
        }
    )


@login_required(login_url='accounts:login')
@require_POST
def archive_receptionist_view(request, pk):
    if not _is_admin(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền lưu trữ lễ tân.'
        )

    receptionist = get_object_or_404(
        LeTan,
        pk=pk,
        is_archived=False,
        profile__is_archived=False
    )

    reason = request.POST.get('reason', '').strip()

    try:
        archive_object(
            obj=receptionist,
            performed_by=request.user,
            reason=reason
        )

        messages.success(
            request,
            f'Đã lưu trữ lễ tân {receptionist.ho_ten} thành công!'
        )

    except ValidationError as error:
        messages.error(
            request,
            'Không thể lưu trữ: ' + ' '.join(error.messages)
        )

    return redirect('archive:manage_receptionists')