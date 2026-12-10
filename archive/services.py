
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.contenttypes.models import ContentType

from accounts.models import Profile, BacSi, LeTan
from .models import ArchiveLog


ALLOWED_MODELS = {
    'accounts.profile',
    'accounts.bacsi',
    'accounts.letan',
    'pets.chunuoi',
    'pets.thucung',
}


def _check_admin(user):
    if not user or not user.is_authenticated or not user.is_active:
        raise ValidationError(
            'Bạn cần đăng nhập để thực hiện thao tác này.'
        )

    if not user.is_superuser:
        try:
            if user.profile.role != 'ADMIN':
                raise ValidationError(
                    'Chỉ quản trị viên mới được thực hiện thao tác này.'
                )
        except Profile.DoesNotExist:
            raise ValidationError(
                'Tài khoản chưa được cấp quyền quản trị.'
            )


def _check_supported_object(obj):
    model_label = obj._meta.label_lower

    if model_label not in ALLOWED_MODELS:
        raise ValidationError(
            'Đối tượng này chưa được hỗ trợ lưu trữ.'
        )

    if not hasattr(obj, 'is_archived') or not hasattr(obj, 'archived_at'):
        raise ValidationError(
            'Đối tượng chưa có trường trạng thái lưu trữ.'
        )


def _get_profile(obj):
    if isinstance(obj, Profile):
        return obj

    if isinstance(obj, (BacSi, LeTan)):
        return obj.profile

    return None


def _has_archived_account_record(profile):
    """
    Kiểm tra Profile, hồ sơ bác sĩ và lễ tân
    có bản ghi nào đang được lưu trữ hay không.
    """
    if profile.is_archived:
        return True

    try:
        if profile.bac_si.is_archived:
            return True
    except BacSi.DoesNotExist:
        pass

    try:
        if profile.le_tan.is_archived:
            return True
    except LeTan.DoesNotExist:
        pass

    return False


@transaction.atomic
def archive_object(obj, performed_by, reason=''):
    _check_admin(performed_by)
    _check_supported_object(obj)

    if obj.is_archived:
        raise ValidationError(
            'Đối tượng này đã được lưu trữ.'
        )

    profile = _get_profile(obj)

    # Không cho phép quản trị viên tự vô hiệu hóa tài khoản của mình.
    if profile and profile.user_id == performed_by.id:
        raise ValidationError(
            'Bạn không thể tự lưu trữ hồ sơ gắn với tài khoản đang sử dụng.'
        )

    if profile:
        # Chỉ ghi nhận trạng thái ban đầu ở lần lưu trữ đầu tiên.
        if not _has_archived_account_record(profile):
            profile.was_active_before_archive = profile.user.is_active
            profile.save(update_fields=['was_active_before_archive'])

        # Vô hiệu hóa tài khoản khi hồ sơ liên quan được lưu trữ.
        if profile.user.is_active:
            profile.user.is_active = False
            profile.user.save(update_fields=['is_active'])

    obj.is_archived = True
    obj.archived_at = timezone.now()
    obj.save(update_fields=['is_archived', 'archived_at'])

    ArchiveLog.objects.create(
        content_type=ContentType.objects.get_for_model(obj),
        object_id=obj.pk,
        action='ARCHIVE',
        performed_by=performed_by,
        reason=reason
    )

    return obj


@transaction.atomic
def restore_object(obj, performed_by, reason=''):
    _check_admin(performed_by)
    _check_supported_object(obj)

    if not obj.is_archived:
        raise ValidationError(
            'Đối tượng này chưa được lưu trữ.'
        )

    obj.is_archived = False
    obj.archived_at = None
    obj.save(update_fields=['is_archived', 'archived_at'])

    profile = _get_profile(obj)

    if profile:
        # Chỉ kích hoạt lại khi tất cả hồ sơ liên quan đã được khôi phục.
        if not _has_archived_account_record(profile):
            if profile.was_active_before_archive:
                profile.user.is_active = True
                profile.user.save(update_fields=['is_active'])

    ArchiveLog.objects.create(
        content_type=ContentType.objects.get_for_model(obj),
        object_id=obj.pk,
        action='RESTORE',
        performed_by=performed_by,
        reason=reason
    )

    return obj
