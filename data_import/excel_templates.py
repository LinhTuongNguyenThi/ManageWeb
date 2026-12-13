
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def create_customer_pet_template():
    workbook = Workbook()

    # ==========================================
    # SHEET 1: HUONG_DAN
    # ==========================================
    guide = workbook.active
    guide.title = 'HUONG_DAN'

    guide.append(['HUONG DAN NHAP DU LIEU KHACH HANG VA THU CUNG'])
    guide.append([])
    guide.append(['NGUYEN TAC'])
    guide.append([
        'Khong nhap khoa chinh PostgreSQL. '
        'He thong tu dong tao MaChuNuoi va MaThuCung.'
    ])
    guide.append([
        'Khong nhap mat khau. He thong tao tai khoan '
        'khong co mat khau dang nhap ban dau.'
    ])
    guide.append([
        'ADMIN se cap mat khau tam thoi cho khach hang.'
    ])
    guide.append([])
    guide.append(['SHEET CHU_NUOI'])
    guide.append(['MaChuNuoiFile', 'Ma tham chieu duy nhat trong file'])
    guide.append(['Username', 'Bat buoc, khong trung ten dang nhap'])
    guide.append(['HoTen', 'Bat buoc'])
    guide.append(['SoDienThoai', 'Bat buoc, khong trung trong he thong'])
    guide.append(['Email', 'Khong bat buoc'])
    guide.append(['DiaChi', 'Bat buoc'])
    guide.append([])
    guide.append(['SHEET THU_CUNG'])
    guide.append(['MaThuCungFile', 'Ma tham chieu duy nhat trong file'])
    guide.append(['MaChuNuoiFile', 'Bat buoc, phai ton tai trong sheet CHU_NUOI'])
    guide.append(['TenThuCung', 'Bat buoc'])
    guide.append(['Loai', 'Bat buoc'])
    guide.append(['Giong', 'Khong bat buoc'])
    guide.append(['NgaySinh', 'Khong bat buoc, dinh dang YYYY-MM-DD'])
    guide.append(['GioiTinh', 'Bat buoc, vi du: Duc, Cai, Khong ro'])

    # ==========================================
    # SHEET 2: CHU_NUOI
    # ==========================================
    owners = workbook.create_sheet('CHU_NUOI')

    owners.append([
        'MaChuNuoiFile',
        'Username',
        'HoTen',
        'SoDienThoai',
        'Email',
        'DiaChi',
    ])

    owners.append([
        'KH001',
        'khachhang001',
        'Nguyen Van An',
        '0901234567',
        'an@example.com',
        'Ha Noi',
    ])

    owners.append([
        'KH002',
        'khachhang002',
        'Tran Thi Binh',
        '0907654321',
        '',
        'Ha Noi',
    ])

    # ==========================================
    # SHEET 3: THU_CUNG
    # ==========================================
    pets = workbook.create_sheet('THU_CUNG')

    pets.append([
        'MaThuCungFile',
        'MaChuNuoiFile',
        'TenThuCung',
        'Loai',
        'Giong',
        'NgaySinh',
        'GioiTinh',
    ])

    pets.append([
        'TC001',
        'KH001',
        'Milo',
        'Cho',
        'Golden Retriever',
        '2022-05-10',
        'Duc',
    ])

    pets.append([
        'TC002',
        'KH001',
        'Lucky',
        'Meo',
        'Anh long ngan',
        '2023-03-15',
        'Cai',
    ])

    pets.append([
        'TC003',
        'KH002',
        'Bong',
        'Cho',
        'Poodle',
        '2021-08-20',
        'Cai',
    ])

    # ==========================================
    # FORMAT CAC SHEET
    # ==========================================
    header_fill = PatternFill(
        fill_type='solid',
        fgColor='F28C28'
    )

    header_font = Font(
        bold=True,
        color='FFFFFF'
    )

    for sheet in workbook.worksheets:
        sheet.freeze_panes = 'A2'

        for cell in sheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(
                horizontal='center',
                vertical='center'
            )

        for column in sheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)

            for cell in column:
                if cell.value is not None:
                    max_length = max(
                        max_length,
                        len(str(cell.value))
                    )

            sheet.column_dimensions[column_letter].width = min(
                max(max_length + 4, 15),
                55
            )

        sheet.sheet_view.showGridLines = False

    guide.column_dimensions['A'].width = 35
    guide.column_dimensions['B'].width = 75

    return workbook
