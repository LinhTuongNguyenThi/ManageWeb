
import logging
from datetime import date

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.db.models import Value
from django.db.models.functions import Lower, Trim
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect

from .excel_templates import create_customer_pet_template
from .import_services import validate_customer_pet_workbook

from pets.models import ChuNuoi, ThuCung


logger = logging.getLogger(__name__)

User = get_user_model()

MAX_UPLOAD_SIZE = 5 * 1024 * 1024


# =====================================================
# 1. KIỂM TRA QUYỀN
# =====================================================

def can_import_data(user):
    if user.is_superuser:
        return True

    try:
        return user.profile.role in ['ADMIN', 'RECEPTIONIST']
    except Exception:
        return False


# =====================================================
# 2. HÀM KIỂM TRA DỮ LIỆU
# =====================================================

def clean_model_field(model, field_name, value):
    """
    Kiểm tra dữ liệu theo định nghĩa trường trong Model:
    - Kiểu dữ liệu
    - Độ dài tối đa
    - Trường bắt buộc
    - Validators
    - Choices (nếu có)
    """
    field = model._meta.get_field(field_name)
    return field.clean(value, None)


def clean_import_data(owners, pets):
    """
    Kiểm tra lại toàn bộ dữ liệu trước khi ghi vào database.
    Không sử dụng validate_password vì tài khoản Excel
    sẽ được tạo với mật khẩu không sử dụng được.
    """

    cleaned_owners = []
    cleaned_pets = []

    owner_codes = set()
    usernames = set()
    phones = set()
    emails = set()

    # -------------------------------------------------
    # Kiểm tra chủ nuôi
    # -------------------------------------------------

    for index, owner in enumerate(owners, start=1):
        try:
            owner_code = str(owner.get('MaChuNuoiFile', '')).strip()
            username = str(owner.get('Username', '')).strip()
            full_name = str(owner.get('HoTen', '')).strip()
            phone = str(owner.get('SoDienThoai', '')).strip()
            email = str(owner.get('Email') or '').strip()
            address = str(owner.get('DiaChi') or '').strip()

            if not owner_code:
                raise ValidationError('Thiếu mã chủ nuôi trong file.')

            if owner_code in owner_codes:
                raise ValidationError(
                    f'Mã chủ nuôi {owner_code} bị trùng trong file.'
                )

            owner_codes.add(owner_code)

            # Kiểm tra username theo quy tắc Django
            username = clean_model_field(
                User,
                'username',
                username
            )

            if username in usernames:
                raise ValidationError(
                    f'Username {username} bị trùng trong file.'
                )

            usernames.add(username)

            # Kiểm tra các trường của chủ nuôi
            full_name = clean_model_field(
                ChuNuoi,
                'ho_ten',
                full_name
            )

            phone = clean_model_field(
                ChuNuoi,
                'so_dien_thoai',
                phone
            )

            address = clean_model_field(
                ChuNuoi,
                'dia_chi',
                address
            )

            if email:
                email = clean_model_field(
                    ChuNuoi,
                    'email',
                    email
                )
                normalized_email = email.strip().lower()

                if normalized_email in emails:
                    raise ValidationError(
                        f'Email {email} bị trùng trong file.'
                    )

                emails.add(normalized_email)
            else:
                email = None

            if phone in phones:
                raise ValidationError(
                    f'Số điện thoại {phone} bị trùng trong file.'
                )

            phones.add(phone)

            cleaned_owners.append({
                'MaChuNuoiFile': owner_code,
                'Username': username,
                'HoTen': full_name,
                'SoDienThoai': phone,
                'Email': email,
                'DiaChi': address,
            })

        except ValidationError as error:
            raise ValidationError(
                f'Dòng chủ nuôi {index}: {"; ".join(error.messages)}'
            )

        except (KeyError, TypeError, AttributeError):
            raise ValidationError(
                f'Dữ liệu chủ nuôi tại dòng {index} không hợp lệ.'
            )

    # -------------------------------------------------
    # Kiểm tra thú cưng
    # -------------------------------------------------

    pet_codes = set()

    for index, pet in enumerate(pets, start=1):
        try:
            pet_code = str(pet.get('MaThuCungFile', '')).strip()
            owner_code = str(pet.get('MaChuNuoiFile', '')).strip()

            if not owner_code or owner_code not in owner_codes:
                raise ValidationError(
                    f'Mã chủ nuôi {owner_code or "(trống)"} '
                    'không tồn tại trong sheet CHU_NUOI.'
                )

            if not pet_code:
                raise ValidationError('Thiếu mã thú cưng trong file.')

            if pet_code in pet_codes:
                raise ValidationError(
                    f'Mã thú cưng {pet_code} bị trùng trong file.'
                )

            pet_codes.add(pet_code)

            pet_name = clean_model_field(
                ThuCung,
                'ten_thu_cung',
                str(pet.get('TenThuCung', '')).strip()
            )

            species = clean_model_field(
                ThuCung,
                'loai',
                str(pet.get('Loai', '')).strip()
            )

            breed = clean_model_field(
                ThuCung,
                'giong',
                str(pet.get('Giong') or '').strip()
            )

            gender = clean_model_field(
                ThuCung,
                'gioi_tinh',
                str(pet.get('GioiTinh', '')).strip()
            )

            raw_birth_date = pet.get('NgaySinh')

            if raw_birth_date:
                birth_date = clean_model_field(
                    ThuCung,
                    'ngay_sinh',
                    raw_birth_date
                )
            else:
                birth_date = None

            cleaned_pets.append({
                'MaThuCungFile': pet_code,
                'MaChuNuoiFile': owner_code,
                'TenThuCung': pet_name,
                'Loai': species,
                'Giong': breed,
                'NgaySinh': birth_date,
                'GioiTinh': gender,
            })

        except ValidationError as error:
            raise ValidationError(
                f'Dòng thú cưng {index}: {"; ".join(error.messages)}'
            )

        except (KeyError, TypeError, AttributeError):
            raise ValidationError(
                f'Dữ liệu thú cưng tại dòng {index} không hợp lệ.'
            )

    return cleaned_owners, cleaned_pets


# =====================================================
# 3. TRANG QUẢN LÝ NHẬP DỮ LIỆU
# =====================================================

@login_required
def import_dashboard_view(request):
    if not can_import_data(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền truy cập chức năng nhập dữ liệu.'
        )

    return render(
        request,
        'data_import/import_dashboard.html'
    )


# =====================================================
# 4. TẢI FILE EXCEL MẪU
# =====================================================

@login_required
def download_customer_pet_template(request):
    if not can_import_data(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền tải file nhập dữ liệu.'
        )

    workbook = create_customer_pet_template()

    response = HttpResponse(
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

    response['Content-Disposition'] = (
        'attachment; filename="Mau_Nhap_Khach_Hang_Thu_Cung.xlsx"'
    )

    workbook.save(response)

    return response


# =====================================================
# 5. TẢI FILE LÊN VÀ XEM TRƯỚC
# =====================================================

@login_required
def upload_customer_pet_view(request):
    if not can_import_data(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền nhập dữ liệu.'
        )

    if request.method != 'POST':
        return redirect('data_import:dashboard')

    uploaded_file = request.FILES.get('excel_file')

    if not uploaded_file:
        messages.error(request, 'Vui lòng chọn file Excel.')
        return redirect('data_import:dashboard')

    if not uploaded_file.name.lower().endswith('.xlsx'):
        messages.error(
            request,
            'Chỉ chấp nhận file Excel định dạng .xlsx.'
        )
        return redirect('data_import:dashboard')

    if uploaded_file.size > MAX_UPLOAD_SIZE:
        messages.error(
            request,
            'File không được vượt quá 5 MB.'
        )
        return redirect('data_import:dashboard')

    try:
        result = validate_customer_pet_workbook(uploaded_file)

    except Exception:
        logger.exception('Lỗi khi đọc file Excel nhập chủ nuôi và thú cưng.')

        messages.error(
            request,
            'Không thể đọc file Excel. Vui lòng kiểm tra lại cấu trúc file mẫu.'
        )
        return redirect('data_import:dashboard')

    if result['errors']:
        request.session.pop('customer_pet_import', None)

        return render(
            request,
            'data_import/import_preview.html',
            {
                'errors': result['errors'],
                'owners': result['owners'],
                'pets': result['pets'],
                'is_valid': False,
            }
        )

    try:
        owners, pets = clean_import_data(
            result['owners'],
            result['pets']
        )

    except ValidationError as error:
        request.session.pop('customer_pet_import', None)

        return render(
            request,
            'data_import/import_preview.html',
            {
                'errors': error.messages,
                'owners': result['owners'],
                'pets': result['pets'],
                'is_valid': False,
            }
        )

    # Chuyển ngày sinh thành chuỗi để session JSON lưu được.
    pets_for_session = []

    for pet in pets:
        pet_data = pet.copy()

        if pet_data.get('NgaySinh'):
            pet_data['NgaySinh'] = pet_data['NgaySinh'].isoformat()

        pets_for_session.append(pet_data)

    request.session['customer_pet_import'] = {
        'owners': owners,
        'pets': pets_for_session,
    }

    return render(
        request,
        'data_import/import_preview.html',
        {
            'owners': owners,
            'pets': pets,
            'errors': [],
            'is_valid': True,
        }
    )


# =====================================================
# 6. XÁC NHẬN NHẬP DỮ LIỆU
# =====================================================

@login_required
def confirm_customer_pet_import_view(request):
    if request.method != 'POST':
        return redirect('data_import:dashboard')

    if not can_import_data(request.user):
        return HttpResponseForbidden(
            'Bạn không có quyền nhập dữ liệu.'
        )

    import_data = request.session.get('customer_pet_import')

    if not import_data:
        messages.error(
            request,
            'Không tìm thấy dữ liệu xem trước. Vui lòng tải file lên lại.'
        )
        return redirect('data_import:dashboard')

    owners = import_data.get('owners', [])
    pets = import_data.get('pets', [])

    if not owners:
        messages.error(
            request,
            'File nhập không có dữ liệu chủ nuôi.'
        )
        return redirect('data_import:dashboard')

    try:
        # Kiểm tra lại dữ liệu trước khi ghi database.
        owners, pets = clean_import_data(owners, pets)

        with transaction.atomic():

            usernames = [
                owner['Username']
                for owner in owners
            ]

            phones = [
                owner['SoDienThoai']
                for owner in owners
            ]

            emails = [
                owner['Email'].strip().lower()
                for owner in owners
                if owner['Email']
            ]

            # Kiểm tra username đã tồn tại
            if User.objects.filter(username__in=usernames).exists():
                raise ValidationError(
                    'Một hoặc nhiều username đã tồn tại trong hệ thống.'
                )

            # Kiểm tra số điện thoại đã tồn tại
            if ChuNuoi.objects.filter(
                so_dien_thoai__in=phones
            ).exists():
                raise ValidationError(
                    'Một hoặc nhiều số điện thoại đã tồn tại trong hệ thống.'
                )

            # Kiểm tra email đã tồn tại sau khi chuẩn hóa
            if emails:
                existing_email = (
                    ChuNuoi.objects
                    .annotate(
                        normalized_email=Lower(Trim('email'))
                    )
                    .filter(normalized_email__in=emails)
                    .exists()
                )

                if existing_email:
                    raise ValidationError(
                        'Một hoặc nhiều email đã tồn tại trong hệ thống.'
                    )

            owner_map = {}

            # -----------------------------------------
            # Tạo tài khoản và chủ nuôi
            # -----------------------------------------

            for owner in owners:
                username = owner['Username']
                full_name = owner['HoTen']
                email = owner['Email']

                # Signal trong accounts/signals.py
                # sẽ tự động tạo Profile khi User được tạo.
                user = User.objects.create_user(
                    username=username,
                    email=email or '',
                    password=None,
                    first_name=full_name
                )

                # Bảo đảm tài khoản không có mật khẩu sử dụng được.
                user.set_unusable_password()
                user.save(update_fields=['password'])

                # Lấy Profile đã được signal tạo tự động.
                profile = user.profile

                # Đảm bảo tài khoản nhập từ Excel là CUSTOMER.
                if profile.role != 'CUSTOMER':
                    profile.role = 'CUSTOMER'
                    profile.save(update_fields=['role'])

                chu_nuoi = ChuNuoi.objects.create(
                    profile=profile,
                    ho_ten=full_name,
                    so_dien_thoai=owner['SoDienThoai'],
                    email=email,
                    dia_chi=owner['DiaChi']
                )

                owner_map[owner['MaChuNuoiFile']] = chu_nuoi

            # -----------------------------------------
            # Tạo thú cưng và liên kết chủ nuôi
            # -----------------------------------------

            for pet in pets:
                owner_code = pet['MaChuNuoiFile']
                chu_nuoi = owner_map.get(owner_code)

                if chu_nuoi is None:
                    raise ValidationError(
                        f'Không tìm thấy chủ nuôi có mã file {owner_code}.'
                    )

                ngay_sinh = pet['NgaySinh']

                if ngay_sinh and not isinstance(ngay_sinh, date):
                    ngay_sinh = date.fromisoformat(str(ngay_sinh))

                ThuCung.objects.create(
                    chu_nuoi=chu_nuoi,
                    ten_thu_cung=pet['TenThuCung'],
                    loai=pet['Loai'],
                    giong=pet['Giong'],
                    ngay_sinh=ngay_sinh,
                    gioi_tinh=pet['GioiTinh']
                )

        # Chỉ xóa dữ liệu session sau khi giao dịch thành công.
        request.session.pop('customer_pet_import', None)

        messages.success(
            request,
            (
                f'Nhập dữ liệu thành công: '
                f'{len(owners)} chủ nuôi và {len(pets)} thú cưng.'
            )
        )

        return redirect('data_import:dashboard')

    except ValidationError as error:
        messages.error(
            request,
            'Không thể nhập dữ liệu: ' + '; '.join(error.messages)
        )
        return redirect('data_import:dashboard')

    except IntegrityError:
        logger.exception(
            'Vi phạm ràng buộc database khi nhập chủ nuôi và thú cưng.'
        )

        messages.error(
            request,
            'Dữ liệu bị trùng hoặc vi phạm ràng buộc cơ sở dữ liệu. '
            'Không có dữ liệu nào được nhập.'
        )
        return redirect('data_import:dashboard')

    except Exception:
        logger.exception(
            'Lỗi nội bộ khi xác nhận nhập chủ nuôi và thú cưng.'
        )

        messages.error(
            request,
            'Đã xảy ra lỗi khi nhập dữ liệu. '
            'Vui lòng kiểm tra file và thử lại.'
        )
        return redirect('data_import:dashboard')
