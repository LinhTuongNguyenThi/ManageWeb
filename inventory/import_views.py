
import csv
import io
import json
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from openpyxl import load_workbook

from .models import Thuoc, DichVu


MAX_IMPORT_ROWS = 500

IMPORT_CONFIG = {
    'medicines': {
        'model': Thuoc,
        'required': ['ten_thuoc', 'don_vi_tinh', 'don_gia'],
        'headers': ['ten_thuoc', 'don_vi_tinh', 'don_gia'],
        'labels': ['Tên thuốc', 'Đơn vị tính', 'Đơn giá'],
    },
    'services': {
        'model': DichVu,
        'required': ['ten_dich_vu', 'don_gia', 'loai_dich_vu'],
        'headers': ['ten_dich_vu', 'don_gia', 'mo_ta', 'loai_dich_vu'],
        'labels': ['Tên dịch vụ', 'Đơn giá', 'Mô tả', 'Loại dịch vụ'],
    },
}


def _can_import(user):
    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    try:
        return user.profile.role in ['ADMIN', 'RECEPTIONIST']
    except Exception:
        return False


def _read_upload(uploaded_file):
    filename = uploaded_file.name.lower()

    if filename.endswith('.csv'):
        content = uploaded_file.read().decode('utf-8-sig')
        sample = content[:2048]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=',;\t')
        except csv.Error:
            dialect = csv.excel

        return list(csv.reader(io.StringIO(content), dialect))

    if filename.endswith('.xlsx'):
        workbook = load_workbook(
            uploaded_file,
            read_only=True,
            data_only=True
        )
        worksheet = workbook.active
        rows = list(worksheet.iter_rows(values_only=True))
        workbook.close()
        return [list(row) for row in rows]

    raise ValueError('Chỉ hỗ trợ file .csv hoặc .xlsx.')


def _clean_cell(value):
    if value is None:
        return ''
    return str(value).strip()


def _parse_decimal(value):
    raw = _clean_cell(value).replace(',', '')
    if not raw:
        raise ValueError('Đơn giá không được để trống.')

    try:
        number = Decimal(raw)
    except InvalidOperation:
        raise ValueError('Đơn giá không phải là số hợp lệ.')

    if not number.is_finite() or number < 0:
        raise ValueError('Đơn giá phải là số không âm.')

    if number.as_tuple().exponent < -2:
        raise ValueError('Đơn giá chỉ được có tối đa 2 chữ số thập phân.')

    if number >= Decimal('10000000000'):
        raise ValueError('Đơn giá vượt quá giới hạn cho phép.')

    return number


def _validate_rows(category, raw_rows):
    config = IMPORT_CONFIG[category]
    headers = [_clean_cell(value).lower() for value in raw_rows[0]]

    indexes = {}
    for required_header in config['required']:
        if required_header not in headers:
            raise ValueError(
                f'Thiếu cột bắt buộc "{required_header}" trong file.'
            )
        indexes[required_header] = headers.index(required_header)

    for optional_header in config['headers']:
        if optional_header in headers:
            indexes[optional_header] = headers.index(optional_header)

    validated = []
    errors = []
    seen_names = set()

    for row_number, row in enumerate(raw_rows[1:], start=2):
        if not any(_clean_cell(value) for value in row):
            continue

        if len(row) < len(headers):
            row = row + [''] * (len(headers) - len(row))

        try:
            data = {
                key: _clean_cell(row[index])
                for key, index in indexes.items()
            }

            for field in config['required']:
                if not data.get(field):
                    raise ValueError(f'Thiếu dữ liệu ở cột {field}.')

            if category == 'medicines':
                name = data['ten_thuoc']
                data['don_gia'] = str(_parse_decimal(data['don_gia']))
                data['ten_thuoc'] = name
                data['don_vi_tinh'] = data['don_vi_tinh']

            else:
                name = data['ten_dich_vu']
                data['don_gia'] = str(_parse_decimal(data['don_gia']))
                data.setdefault('mo_ta', '')
                data['ten_dich_vu'] = name

            normalized_name = name.strip().casefold()

            if normalized_name in seen_names:
                raise ValueError('Tên bị trùng trong chính file nhập.')

            seen_names.add(normalized_name)

            model = config['model']
            name_field = (
                'ten_thuoc' if category == 'medicines'
                else 'ten_dich_vu'
            )

            if model.objects.filter(
                **{f'{name_field}__iexact': name}
            ).exists():
                raise ValueError('Tên đã tồn tại trong cơ sở dữ liệu.')

            validated.append(data)

        except (ValueError, IndexError, InvalidOperation) as exc:
            errors.append({
                'row': row_number,
                'message': str(exc),
            })

    return validated, errors


@login_required
def import_data_view(request, category):
    if not _can_import(request.user):
        messages.error(request, 'Bạn không có quyền nhập dữ liệu.')
        return redirect('inventory:inventory_dashboard')

    if category not in IMPORT_CONFIG:
        messages.error(request, 'Loại dữ liệu không hợp lệ.')
        return redirect('inventory:inventory_dashboard')

    if request.method == 'POST':
        uploaded_file = request.FILES.get('file')

        if not uploaded_file:
            messages.error(request, 'Bạn chưa chọn file.')
            return redirect('inventory:import_data', category=category)

        if uploaded_file.size > 5 * 1024 * 1024:
            messages.error(request, 'File không được vượt quá 5 MB.')
            return redirect('inventory:import_data', category=category)

        try:
            raw_rows = _read_upload(uploaded_file)

            if not raw_rows:
                raise ValueError('File không có dữ liệu.')

            if len(raw_rows) - 1 > MAX_IMPORT_ROWS:
                raise ValueError(
                    f'Mỗi lần chỉ được nhập tối đa {MAX_IMPORT_ROWS} dòng.'
                )

            valid_rows, errors = _validate_rows(category, raw_rows)

            request.session['inventory_import_category'] = category
            request.session['inventory_import_rows'] = valid_rows
            request.session['inventory_import_errors'] = errors

            messages.success(
                request,
                f'Đã đọc file: {len(valid_rows)} dòng hợp lệ, '
                f'{len(errors)} dòng có lỗi.'
            )

        except (ValueError, UnicodeDecodeError, csv.Error) as exc:
            messages.error(request, str(exc))

        return redirect('inventory:import_data', category=category)

    session_category = request.session.get('inventory_import_category')

    if session_category != category:
        valid_rows = []
        errors = []
    else:
        valid_rows = request.session.get('inventory_import_rows', [])
        errors = request.session.get('inventory_import_errors', [])

    return render(request, 'inventory/import_data.html', {
        'category': category,
        'valid_rows': valid_rows,
        'errors': errors,
        'config': IMPORT_CONFIG[category],
    })


@login_required
@require_POST
def confirm_import_view(request, category):
    if not _can_import(request.user):
        messages.error(request, 'Bạn không có quyền nhập dữ liệu.')
        return redirect('inventory:inventory_dashboard')

    if category not in IMPORT_CONFIG:
        messages.error(request, 'Loại dữ liệu không hợp lệ.')
        return redirect('inventory:inventory_dashboard')

    if request.session.get('inventory_import_category') != category:
        messages.error(request, 'Phiên xem trước không hợp lệ hoặc đã hết hạn.')
        return redirect('inventory:import_data', category=category)

    rows = request.session.get('inventory_import_rows', [])

    if not rows:
        messages.error(request, 'Không có dòng hợp lệ để nhập.')
        return redirect('inventory:import_data', category=category)

    model = IMPORT_CONFIG[category]['model']

    try:
        with transaction.atomic():
            objects = []

            for row in rows:
                if category == 'medicines':
                    objects.append(Thuoc(
                        ten_thuoc=row['ten_thuoc'],
                        don_vi_tinh=row['don_vi_tinh'],
                        don_gia=Decimal(row['don_gia']),
                        so_luong_ton=0,
                        han_su_dung=None,
                    ))
                else:
                    objects.append(DichVu(
                        ten_dich_vu=row['ten_dich_vu'],
                        don_gia=Decimal(row['don_gia']),
                        mo_ta=row.get('mo_ta') or None,
                        loai_dich_vu=row['loai_dich_vu'],
                    ))

            model.objects.bulk_create(objects)

        request.session.pop('inventory_import_category', None)
        request.session.pop('inventory_import_rows', None)
        request.session.pop('inventory_import_errors', None)

        messages.success(
            request,
            f'Đã nhập thành công {len(objects)} bản ghi.'
        )

    except Exception:
        messages.error(
            request,
            'Không thể nhập dữ liệu. Giao dịch đã được hoàn tác.'
        )

    return redirect('inventory:import_data', category=category)


@login_required
def download_import_template_view(request, category):
    if not _can_import(request.user):
        messages.error(request, 'Bạn không có quyền tải file mẫu.')
        return redirect('inventory:inventory_dashboard')

    if category not in IMPORT_CONFIG:
        messages.error(request, 'Loại dữ liệu không hợp lệ.')
        return redirect('inventory:inventory_dashboard')

    config = IMPORT_CONFIG[category]

    response = HttpResponse(
        content_type='text/csv; charset=utf-8-sig'
    )
    response['Content-Disposition'] = (
        f'attachment; filename="{category}_template.csv"'
    )

    writer = csv.writer(response)
    writer.writerow(config['headers'])

    if category == 'medicines':
        writer.writerow([
            'Vitamin tổng hợp cho chó',
            'Hộp',
            '5000000',
        ])
    else:
        writer.writerow([
            'Khám sức khỏe tổng quát',
            '150000',
            'Khám tổng quát cho thú cưng',
            'Khám bệnh',
        ])

    return response
