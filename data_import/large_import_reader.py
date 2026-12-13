
import csv

from openpyxl import load_workbook


DEFAULT_BATCH_SIZE = 5000


class ImportFileError(Exception):
    """Lỗi định dạng hoặc cấu trúc file nhập dữ liệu."""


def clean_value(value):
    """
    Chuẩn hóa giá trị đọc từ Excel/CSV.
    Giữ nguyên kiểu dữ liệu ngày tháng và số.
    """
    if isinstance(value, str):
        return value.strip()

    return value


def normalize_header(value):
    if value is None:
        return ''

    return str(value).strip()


def validate_headers(headers):
    if not headers:
        raise ImportFileError('File không có dòng tiêu đề.')

    if any(not header for header in headers):
        raise ImportFileError('File có tên cột bị bỏ trống.')

    if len(headers) != len(set(headers)):
        raise ImportFileError('File có tên cột bị trùng.')

    return headers


def row_to_dict(headers, row):
    """
    Chuyển một dòng thành dictionary.
    Không lưu toàn bộ sheet vào RAM.
    """
    result = {}

    for index, header in enumerate(headers):
        value = row[index] if index < len(row) else None
        result[header] = clean_value(value)

    return result


def is_empty_row(row):
    return not any(value not in (None, '') for value in row)


def iter_csv_rows(
    file_obj,
    encoding='utf-8-sig',
    delimiter=','
):
    """
    Đọc CSV từng dòng.

    Mỗi kết quả gồm:
    {
        '_sheet_name': '',
        '_row_number': 2,
        'ColumnA': value,
        ...
    }
    """

    file_obj.seek(0)

    text_file = None

    try:
        import io

        text_file = io.TextIOWrapper(
            file_obj,
            encoding=encoding,
            newline=''
        )

        reader = csv.reader(
            text_file,
            delimiter=delimiter
        )

        try:
            raw_headers = next(reader)
        except StopIteration:
            raise ImportFileError('File CSV đang trống.')

        headers = validate_headers([
            normalize_header(value)
            for value in raw_headers
        ])

        for row_number, row in enumerate(reader, start=2):

            if is_empty_row(row):
                continue

            data = row_to_dict(headers, row)

            data['_sheet_name'] = ''
            data['_row_number'] = row_number

            yield data

    except UnicodeDecodeError as exc:
        raise ImportFileError(
            'Không đọc được bảng mã CSV. '
            'Hãy kiểm tra encoding của file.'
        ) from exc

    finally:
        if text_file is not None:
            # Không đóng file gốc do Django quản lý.
            try:
                text_file.detach()
            except Exception:
                pass


def iter_xlsx_rows(
    file_obj,
    sheet_name=None,
    exclude_sheets=('HUONG_DAN',)
):
    """
    Đọc Excel bằng chế độ read_only.

    Không sử dụng list(sheet.iter_rows()).

    Nếu sheet_name=None:
        Đọc lần lượt tất cả sheet, trừ sheet bị loại trừ.
    """

    file_obj.seek(0)

    try:
        workbook = load_workbook(
            file_obj,
            read_only=True,
            data_only=True
        )

    except Exception as exc:
        raise ImportFileError(
            'Không thể đọc file Excel. '
            'Vui lòng kiểm tra định dạng .xlsx.'
        ) from exc

    try:
        if sheet_name is not None:
            if sheet_name not in workbook.sheetnames:
                raise ImportFileError(
                    f'Không tìm thấy sheet {sheet_name}.'
                )

            selected_sheets = [workbook[sheet_name]]

        else:
            selected_sheets = [
                workbook[name]
                for name in workbook.sheetnames
                if name not in exclude_sheets
            ]

        for sheet in selected_sheets:

            first_row = next(
                sheet.iter_rows(
                    min_row=1,
                    max_row=1,
                    values_only=True
                ),
                None
            )

            if first_row is None:
                continue

            headers = validate_headers([
                normalize_header(value)
                for value in first_row
            ])

            for row_number, row in enumerate(
                sheet.iter_rows(
                    min_row=2,
                    values_only=True
                ),
                start=2
            ):

                if is_empty_row(row):
                    continue

                data = row_to_dict(headers, row)

                data['_sheet_name'] = sheet.title
                data['_row_number'] = row_number

                yield data

    finally:
        workbook.close()


def iter_file_rows(
    file_obj,
    file_format,
    encoding='utf-8-sig',
    delimiter=','
):
    """
    Hàm điều phối đọc CSV hoặc XLSX.
    """

    file_format = file_format.upper()

    if file_format == 'CSV':
        yield from iter_csv_rows(
            file_obj,
            encoding=encoding,
            delimiter=delimiter
        )

    elif file_format == 'XLSX':
        yield from iter_xlsx_rows(file_obj)

    else:
        raise ImportFileError(
            'Định dạng file không được hỗ trợ.'
        )


def iter_batches(rows, batch_size=DEFAULT_BATCH_SIZE):
    """
    Chia dữ liệu thành các batch nhỏ.

    Chỉ giữ tối đa batch_size dòng trong bộ nhớ.
    """

    if batch_size <= 0:
        raise ValueError('batch_size phải lớn hơn 0.')

    batch = []

    for row in rows:
        batch.append(row)

        if len(batch) >= batch_size:
            yield batch
            batch = []

    if batch:
        yield batch
