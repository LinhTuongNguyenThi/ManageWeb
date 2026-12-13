
from datetime import date, datetime
from openpyxl import load_workbook

from django.contrib.auth.models import User

from pets.models import ChuNuoi
from pets.models import ThuCung


MAX_IMPORT_ROWS = 500
REQUIRED_SHEETS = ['HUONG_DAN', 'CHU_NUOI', 'THU_CUNG']

OWNER_HEADERS = [
    'MaChuNuoiFile',
    'Username',
    'HoTen',
    'SoDienThoai',
    'Email',
    'DiaChi',
]

PET_HEADERS = [
    'MaThuCungFile',
    'MaChuNuoiFile',
    'TenThuCung',
    'Loai',
    'Giong',
    'NgaySinh',
    'GioiTinh',
]


def clean_value(value):
    if value is None:
        return ''

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (int, float)):
        return str(value).strip()

    return value


def parse_date(value):
    if value in (None, ''):
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    return date.fromisoformat(str(value).strip())


def read_sheet(sheet, expected_headers, sheet_name, errors):
    rows = list(sheet.iter_rows(values_only=True))

    if not rows:
        errors.append(f'Sheet {sheet_name} đang trống.')
        return []

    headers = [
        str(clean_value(value))
        for value in rows[0]
    ]

    missing_headers = [
        header
        for header in expected_headers
        if header not in headers
    ]

    if missing_headers:
        errors.append(
            f'Sheet {sheet_name} thiếu cột: '
            + ', '.join(missing_headers)
        )
        return []

    if len(rows) - 1 > MAX_IMPORT_ROWS:
        errors.append(
            f'Sheet {sheet_name} vượt quá '
            f'{MAX_IMPORT_ROWS} dòng dữ liệu.'
        )
        return []

    result = []

    for row_number, row in enumerate(rows[1:], start=2):
        if not any(value not in (None, '') for value in row):
            continue

        data = {}

        for header in expected_headers:
            index = headers.index(header)
            value = row[index] if index < len(row) else None
            data[header] = clean_value(value)

        data['_row_number'] = row_number
        result.append(data)

    return result


def validate_customer_pet_workbook(uploaded_file):
    errors = []
    owners = []
    pets = []

    try:
        workbook = load_workbook(
            uploaded_file,
            read_only=True,
            data_only=True
        )
    except Exception:
        return {
            'owners': [],
            'pets': [],
            'errors': ['Không thể đọc file Excel. Vui lòng sử dụng file .xlsx hợp lệ.'],
        }

    try:
        missing_sheets = [
            name
            for name in REQUIRED_SHEETS
            if name not in workbook.sheetnames
        ]

        if missing_sheets:
            return {
                'owners': [],
                'pets': [],
                'errors': [
                    'File thiếu sheet: ' + ', '.join(missing_sheets)
                ],
            }

        owners = read_sheet(
            workbook['CHU_NUOI'],
            OWNER_HEADERS,
            'CHU_NUOI',
            errors
        )

        pets = read_sheet(
            workbook['THU_CUNG'],
            PET_HEADERS,
            'THU_CUNG',
            errors
        )

    finally:
        workbook.close()

    # ==========================================
    # KIEM TRA CHU NUOI
    # ==========================================

    owner_codes = set()
    usernames = set()
    phones = set()
    emails = set()

    for owner in owners:
        row = owner['_row_number']

        code = str(owner['MaChuNuoiFile']).strip()
        username = str(owner['Username']).strip()
        full_name = str(owner['HoTen']).strip()
        phone = str(owner['SoDienThoai']).strip()
        email = str(owner['Email']).strip()
        address = str(owner['DiaChi']).strip()

        if not code:
            errors.append(f'CHU_NUOI dòng {row}: thiếu MaChuNuoiFile.')
        elif code in owner_codes:
            errors.append(f'CHU_NUOI dòng {row}: MaChuNuoiFile bị trùng.')
        else:
            owner_codes.add(code)

        if not username:
            errors.append(f'CHU_NUOI dòng {row}: thiếu Username.')
        elif username in usernames:
            errors.append(f'CHU_NUOI dòng {row}: Username bị trùng trong file.')
        else:
            usernames.add(username)

        if not full_name:
            errors.append(f'CHU_NUOI dòng {row}: thiếu HoTen.')
        elif len(full_name) > 100:
            errors.append(f'CHU_NUOI dòng {row}: HoTen vượt quá 100 ký tự.')

        if not phone:
            errors.append(f'CHU_NUOI dòng {row}: thiếu SoDienThoai.')
        elif len(phone) > 15:
            errors.append(f'CHU_NUOI dòng {row}: SoDienThoai vượt quá 15 ký tự.')
        elif phone in phones:
            errors.append(f'CHU_NUOI dòng {row}: SoDienThoai bị trùng trong file.')
        else:
            phones.add(phone)

        if email:
            normalized_email = email.strip().lower()

            if len(email) > 254:
                errors.append(f'CHU_NUOI dòng {row}: Email vượt quá 254 ký tự.')
            elif normalized_email in emails:
                errors.append(f'CHU_NUOI dòng {row}: Email bị trùng trong file.')
            else:
                emails.add(normalized_email)

        if not address:
            errors.append(f'CHU_NUOI dòng {row}: thiếu DiaChi.')
        elif len(address) > 255:
            errors.append(f'CHU_NUOI dòng {row}: DiaChi vượt quá 255 ký tự.')

        owner['MaChuNuoiFile'] = code
        owner['Username'] = username
        owner['HoTen'] = full_name
        owner['SoDienThoai'] = phone
        owner['Email'] = email or None
        owner['DiaChi'] = address

    # ==========================================
    # KIEM TRA THU CUNG
    # ==========================================

    pet_codes = set()

    for pet in pets:
        row = pet['_row_number']

        code = str(pet['MaThuCungFile']).strip()
        owner_code = str(pet['MaChuNuoiFile']).strip()
        pet_name = str(pet['TenThuCung']).strip()
        species = str(pet['Loai']).strip()
        breed = str(pet['Giong']).strip()
        gender = str(pet['GioiTinh']).strip()

        if not code:
            errors.append(f'THU_CUNG dòng {row}: thiếu MaThuCungFile.')
        elif code in pet_codes:
            errors.append(f'THU_CUNG dòng {row}: MaThuCung bị trùng trong file.')
        else:
            pet_codes.add(code)

        if not owner_code:
            errors.append(f'THU_CUNG dòng {row}: thiếu MaChuNuoiFile.')
        elif owner_code not in owner_codes:
            errors.append(
                f'THU_CUNG dòng {row}: không tìm thấy chủ nuôi '
                f'{owner_code} trong sheet CHU_NUOI.'
            )

        if not pet_name:
            errors.append(f'THU_CUNG dòng {row}: thiếu TenThuCung.')
        elif len(pet_name) > 100:
            errors.append(f'THU_CUNG dòng {row}: TenThuCung vượt quá 100 ký tự.')

        if not species:
            errors.append(f'THU_CUNG dòng {row}: thiếu Loai.')
        elif len(species) > 50:
            errors.append(f'THU_CUNG dòng {row}: Loai vượt quá 50 ký tự.')

        if len(breed) > 100:
            errors.append(f'THU_CUNG dòng {row}: Giong vượt quá 100 ký tự.')

        if not gender:
            errors.append(f'THU_CUNG dòng {row}: thiếu GioiTinh.')
        elif len(gender) > 10:
            errors.append(f'THU_CUNG dòng {row}: GioiTinh vượt quá 10 ký tự.')

        raw_date = pet['NgaySinh']

        try:
            parsed_date = parse_date(raw_date)
            if parsed_date and parsed_date > date.today():
                errors.append(f'THU_CUNG dòng {row}: NgaySinh không được ở tương lai.')
        except (ValueError, TypeError):
            parsed_date = None
            errors.append(
                f'THU_CUNG dòng {row}: NgaySinh không hợp lệ. '
                'Dùng định dạng YYYY-MM-DD.'
            )

        pet['MaThuCungFile'] = code
        pet['MaChuNuoiFile'] = owner_code
        pet['TenThuCung'] = pet_name
        pet['Loai'] = species
        pet['Giong'] = breed or None
        pet['NgaySinh'] = parsed_date.isoformat() if parsed_date else None
        pet['GioiTinh'] = gender

    # ==========================================
    # KIEM TRA DU LIEU DA TON TAI
    # ==========================================

    if usernames:
        existing_usernames = set(
            User.objects.filter(
                username__in=usernames
            ).values_list('username', flat=True)
        )

        for owner in owners:
            if owner['Username'] in existing_usernames:
                errors.append(
                    f"Username '{owner['Username']}' đã tồn tại trong hệ thống."
                )

    if phones:
        existing_phones = set(
            ChuNuoi.objects.filter(
                so_dien_thoai__in=phones
            ).values_list('so_dien_thoai', flat=True)
        )

        for owner in owners:
            if owner['SoDienThoai'] in existing_phones:
                errors.append(
                    f"SoDienThoai '{owner['SoDienThoai']}' đã tồn tại."
                )

    if emails:
        existing_emails = set(
            email.strip().lower()
            for email in ChuNuoi.objects.exclude(
                email__isnull=True
            ).exclude(
                email=''
            ).values_list('email', flat=True)
        )

        for owner in owners:
            email = owner['Email']

            if email and email.strip().lower() in existing_emails:
                errors.append(
                    f"Email '{email}' đã tồn tại trong hệ thống."
                )

    return {
        'owners': owners,
        'pets': pets,
        'errors': errors,
    }
