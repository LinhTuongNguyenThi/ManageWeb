
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import (
    PermissionDenied,
    ObjectDoesNotExist,
)
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from appointments.models import LichHen

from inventory.models import (
    Thuoc,
    DichVu,
    LoThuoc,
    LichSuXuatKho,
)

from .models import (
    BenhAn,
    DonThuoc,
    ChiTietDichVu,
)

from .forms import (
    BenhAnForm,
    DonThuocForm,
    ChiTietDichVuForm,
)


# =========================================================
# 1. CÁC HÀM HỖ TRỢ PHÂN QUYỀN
# =========================================================

def _get_role(user):
    """Lấy vai trò của tài khoản."""

    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role

    except (AttributeError, ObjectDoesNotExist):
        return None


def _get_profile(user):
    """Lấy Profile của tài khoản."""

    try:
        return user.profile

    except (AttributeError, ObjectDoesNotExist):
        return None


def _is_assigned_doctor(user, appointment):
    """Kiểm tra bác sĩ đăng nhập có được phân công vào lịch hẹn không."""

    if not appointment.bac_si_id:
        return False

    try:
        return appointment.bac_si.profile.user_id == user.id

    except (AttributeError, ObjectDoesNotExist):
        return False


def _can_view_medical(user, appointment):
    """Kiểm tra quyền xem bệnh án."""

    role = _get_role(user)

    if role in ['ADMIN', 'RECEPTIONIST']:
        return True

    if role == 'DOCTOR':
        return _is_assigned_doctor(user, appointment)

    return False


def _can_manage_medical(user, appointment):
    """Chỉ ADMIN và bác sĩ được phân công mới được sửa bệnh án."""

    role = _get_role(user)

    if role == 'ADMIN':
        return True

    if role == 'DOCTOR':
        return _is_assigned_doctor(user, appointment)

    return False


def _has_active_invoice(benh_an):
    """
    Kiểm tra bệnh án đã có hóa đơn còn hiệu lực hay chưa.

    Hóa đơn chưa thanh toán và đã thanh toán đều được xem
    là hóa đơn còn hiệu lực.
    """

    return benh_an.hoa_dons.exclude(
        trang_thai_thanh_toan='DA_HUY'
    ).exists()


# =========================================================
# 2. DANH SÁCH BỆNH ÁN
# =========================================================

@login_required(login_url='accounts:login')
def benh_an_list_view(request):
    """Hiển thị danh sách bệnh án."""

    role = _get_role(request.user)

    if role not in ['ADMIN', 'RECEPTIONIST', 'DOCTOR']:
        raise PermissionDenied(
            'Bạn không có quyền xem danh sách bệnh án.'
        )

    benh_ans = BenhAn.objects.select_related(
        'lich_hen',
        'lich_hen__thu_cung',
        'lich_hen__thu_cung__chu_nuoi',
        'lich_hen__bac_si',
    )

    # Bác sĩ chỉ xem bệnh án thuộc lịch hẹn được phân công.
    if role == 'DOCTOR':
        benh_ans = benh_ans.filter(
            lich_hen__bac_si__profile__user=request.user
        )

    keyword = request.GET.get('q', '').strip()

    if keyword:
        benh_ans = benh_ans.filter(
            lich_hen__thu_cung__ten_thu_cung__icontains=keyword
        )

    return render(
        request,
        'medical/medical_list.html',
        {
            'benh_ans': benh_ans,
            'keyword': keyword,
            'role': role,
        }
    )


# =========================================================
# 3. TẠO BỆNH ÁN
# =========================================================

@login_required(login_url='accounts:login')
def benh_an_create_view(request, appointment_id):
    """Tạo bệnh án cho một lịch hẹn."""

    if request.method == 'POST':
        form = BenhAnForm(request.POST)

    else:
        form = BenhAnForm(
            initial={
                'ngay_kham': timezone.localdate(),
            }
        )

    with transaction.atomic():

        # Khóa lịch hẹn để hạn chế hai yêu cầu tạo bệnh án đồng thời.
        appointment = get_object_or_404(
            LichHen.objects.select_for_update().select_related(
                'bac_si',
                'bac_si__profile',
                'thu_cung',
                'thu_cung__chu_nuoi',
            ),
            pk=appointment_id,
        )

        if not _can_manage_medical(request.user, appointment):
            raise PermissionDenied(
                'Bạn không có quyền tạo bệnh án này.'
            )

        if appointment.trang_thai not in [
            'DA_XAC_NHAN',
            'HOAN_THANH',
        ]:
            messages.error(
                request,
                'Chỉ có thể tạo bệnh án cho lịch hẹn đã xác nhận hoặc hoàn thành.'
            )

            return redirect(
                'appointments:detail',
                pk=appointment.pk
            )

        # Kiểm tra bệnh án đã tồn tại chưa.
        benh_an_cu = BenhAn.objects.filter(
            lich_hen=appointment
        ).first()

        if benh_an_cu:
            messages.warning(
                request,
                'Lịch hẹn này đã có bệnh án.'
            )

            return redirect(
                'medical:detail',
                pk=benh_an_cu.pk
            )

        if request.method == 'POST' and form.is_valid():

            benh_an = form.save(commit=False)
            benh_an.lich_hen = appointment
            benh_an.save()

            messages.success(
                request,
                'Tạo bệnh án thành công.'
            )

            return redirect(
                'medical:detail',
                pk=benh_an.pk
            )

    return render(
        request,
        'medical/medical_form.html',
        {
            'form': form,
            'appointment': appointment,
            'page_title': 'Tạo bệnh án',
        }
    )


# =========================================================
# 4. CHI TIẾT BỆNH ÁN
# =========================================================

@login_required(login_url='accounts:login')
def benh_an_detail_view(request, pk):
    """Xem chi tiết bệnh án và tổng hợp chi phí."""

    benh_an = get_object_or_404(
        BenhAn.objects.select_related(
            'lich_hen',
            'lich_hen__thu_cung',
            'lich_hen__thu_cung__chu_nuoi',
            'lich_hen__bac_si',
            'lich_hen__le_tan',
        ).prefetch_related(
            'don_thuocs__thuoc',
            'chi_tiet_dich_vus__dich_vu',
            'hoa_dons',
        ),
        pk=pk,
    )

    if not _can_view_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền xem bệnh án này.'
        )

    role = _get_role(request.user)

    can_manage = _can_manage_medical(
        request.user,
        benh_an.lich_hen
    )

    has_active_invoice = _has_active_invoice(benh_an)

    can_edit_costs = (
        can_manage and not has_active_invoice
    )

    medicine_form = DonThuocForm()
    service_form = ChiTietDichVuForm()

    # Tính tổng tiền thuốc theo đơn giá tại thời điểm kê đơn.
    tong_tien_thuoc = sum(
        (
            item.so_luong * item.don_gia_ap_dung
            for item in benh_an.don_thuocs.all()
        ),
        Decimal('0.00')
    )

    # Tính tổng tiền dịch vụ theo đơn giá đã lưu.
    tong_tien_dich_vu = sum(
        (
            item.so_luong * item.don_gia_ap_dung
            for item in benh_an.chi_tiet_dich_vus.all()
        ),
        Decimal('0.00')
    )

    tong_chi_phi = (
        tong_tien_thuoc + tong_tien_dich_vu
    )

    context = {
        'benh_an': benh_an,
        'medical_record': benh_an,

        'role': role,
        'can_manage': can_manage,
        'can_edit': can_manage,

        'don_thuoc_form': medicine_form,
        'medicine_form': medicine_form,

        'dich_vu_form': service_form,
        'service_form': service_form,

        'tong_tien_thuoc': tong_tien_thuoc,
        'tong_tien_dich_vu': tong_tien_dich_vu,
        'tong_chi_phi': tong_chi_phi,

        'has_active_invoice': has_active_invoice,
        'can_edit_costs': can_edit_costs,
    }

    return render(
        request,
        'medical/medical_detail.html',
        context
    )


# =========================================================
# 5. THÊM THUỐC VÀO BỆNH ÁN - XUẤT KHO FEFO
# =========================================================

@login_required(login_url='accounts:login')
@require_POST
def don_thuoc_add_view(request, pk):
    """
    Thêm thuốc vào bệnh án.

    Quy trình:
    1. Kiểm tra quyền.
    2. Kiểm tra Profile nhân viên.
    3. Kiểm tra hóa đơn.
    4. Khóa thuốc và các lô thuốc.
    5. Xuất kho theo FEFO.
    6. Ghi lịch sử xuất kho.
    7. Cập nhật tồn kho tổng hợp.
    """

    benh_an = get_object_or_404(
        BenhAn.objects.select_related('lich_hen'),
        pk=pk,
    )

    if not _can_manage_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền kê đơn thuốc.'
        )

    # Kiểm tra hồ sơ nhân viên trước khi xuất kho.
    profile = _get_profile(request.user)

    if profile is None:
        messages.error(
            request,
            'Tài khoản chưa có hồ sơ nhân viên để ghi nhận lịch sử xuất kho.'
        )

        return redirect(
            'medical:detail',
            pk=pk
        )

    form = DonThuocForm(request.POST)

    if not form.is_valid():
        messages.error(
            request,
            'Thông tin thuốc chưa hợp lệ. Vui lòng kiểm tra lại.'
        )

        return redirect(
            'medical:detail',
            pk=pk
        )

    thuoc_da_chon = form.cleaned_data['thuoc']
    so_luong = form.cleaned_data['so_luong']
    huong_dan = form.cleaned_data['huong_dan_su_dung']

    ngay_hien_tai = timezone.localdate()

    try:
        with transaction.atomic():

            # Khóa bệnh án.
            benh_an = BenhAn.objects.select_for_update().get(
                pk=pk
            )

            # Kiểm tra lại quyền trên lịch hẹn của bệnh án.
            appointment = LichHen.objects.select_related(
                'bac_si',
                'bac_si__profile',
            ).get(
                pk=benh_an.lich_hen_id
            )

            if not _can_manage_medical(
                request.user,
                appointment
            ):
                raise PermissionDenied(
                    'Bạn không có quyền kê đơn thuốc.'
                )

            # Không cho thêm thuốc nếu bệnh án đã có hóa đơn.
            if _has_active_invoice(benh_an):
                raise ValueError(
                    'Bệnh án đã có hóa đơn chưa bị hủy. '
                    'Không thể thêm thuốc.'
                )

            # Khóa thuốc trước.
            thuoc = Thuoc.objects.select_for_update().get(
                pk=thuoc_da_chon.pk
            )

            # Lấy và khóa các lô còn hàng, chưa hết hạn.
            # FEFO: lô có hạn sử dụng gần nhất được xuất trước.
            cac_lo = list(
                LoThuoc.objects.select_for_update()
                .filter(
                    thuoc=thuoc,
                    so_luong_con_lai__gt=0,
                    han_su_dung__gte=ngay_hien_tai,
                )
                .order_by(
                    'han_su_dung',
                    'pk',
                )
            )

            tong_so_luong_kha_dung = sum(
                lo.so_luong_con_lai
                for lo in cac_lo
            )

            if tong_so_luong_kha_dung < so_luong:
                raise ValueError(
                    f'Không đủ thuốc có thể xuất kho. '
                    f'Hiện chỉ còn {tong_so_luong_kha_dung} '
                    f'{thuoc.don_vi_tinh} trong các lô còn hạn.'
                )

            if thuoc.so_luong_ton < so_luong:
                raise ValueError(
                    'Số lượng tồn kho tổng hợp không khớp '
                    'với số lượng thuốc yêu cầu.'
                )

            # Tạo đơn thuốc và lưu giá tại thời điểm kê đơn.
            don_thuoc = DonThuoc.objects.create(
                benh_an=benh_an,
                thuoc=thuoc,
                so_luong=so_luong,
                don_gia_ap_dung=thuoc.don_gia,
                huong_dan_su_dung=huong_dan,
            )

            # Xuất thuốc theo thứ tự FEFO.
            so_luong_con_can_xuat = so_luong

            for lo in cac_lo:

                if so_luong_con_can_xuat <= 0:
                    break

                so_luong_xuat = min(
                    lo.so_luong_con_lai,
                    so_luong_con_can_xuat,
                )

                lo.so_luong_con_lai -= so_luong_xuat

                lo.save(
                    update_fields=[
                        'so_luong_con_lai'
                    ]
                )

                # Ghi lịch sử xuất kho cho từng lô.
                LichSuXuatKho.objects.create(
                    lo_thuoc=lo,
                    don_thuoc=don_thuoc,
                    profile=profile,
                    so_luong_xuat=so_luong_xuat,
                    ly_do_xuat='KE_DON',
                    ghi_chu=(
                        f'Xuất thuốc theo đơn thuốc '
                        f'{don_thuoc.ma_don_thuoc}'
                    ),
                )

                so_luong_con_can_xuat -= so_luong_xuat

            # Đảm bảo đã xuất đủ số lượng yêu cầu.
            if so_luong_con_can_xuat > 0:
                raise ValueError(
                    'Không thể xuất đủ số lượng thuốc yêu cầu.'
                )

            # Cập nhật tồn kho tổng hợp.
            thuoc.so_luong_ton -= so_luong

            thuoc.save(
                update_fields=[
                    'so_luong_ton'
                ]
            )

        messages.success(
            request,
            'Thêm thuốc vào đơn và xuất kho thành công.'
        )

    except Thuoc.DoesNotExist:
        messages.error(
            request,
            'Không tìm thấy thuốc trong kho.'
        )

    except ValueError as e:
        messages.error(
            request,
            str(e)
        )

    except PermissionDenied:
        raise

    except Exception:
        messages.error(
            request,
            'Có lỗi xảy ra khi xuất kho. '
            'Vui lòng kiểm tra lại dữ liệu.'
        )

    return redirect(
        'medical:detail',
        pk=pk
    )


# =========================================================
# 6. THÊM DỊCH VỤ VÀO BỆNH ÁN
# =========================================================

@login_required(login_url='accounts:login')
@require_POST
def dich_vu_add_view(request, pk):
    """Thêm dịch vụ khám vào bệnh án."""

    benh_an = get_object_or_404(
        BenhAn.objects.select_related('lich_hen'),
        pk=pk,
    )

    if not _can_manage_medical(
        request.user,
        benh_an.lich_hen
    ):
        raise PermissionDenied(
            'Bạn không có quyền thêm dịch vụ.'
        )

    form = ChiTietDichVuForm(request.POST)

    if not form.is_valid():
        messages.error(
            request,
            'Thông tin dịch vụ chưa hợp lệ. Vui lòng kiểm tra lại.'
        )

        return redirect(
            'medical:detail',
            pk=pk
        )

    try:
        with transaction.atomic():

            # Khóa bệnh án.
            benh_an = BenhAn.objects.select_for_update().get(
                pk=pk
            )

            appointment = LichHen.objects.select_related(
                'bac_si',
                'bac_si__profile',
            ).get(
                pk=benh_an.lich_hen_id
            )

            if not _can_manage_medical(
                request.user,
                appointment
            ):
                raise PermissionDenied(
                    'Bạn không có quyền thêm dịch vụ.'
                )

            # Kiểm tra hóa đơn còn hiệu lực.
            if _has_active_invoice(benh_an):
                raise ValueError(
                    'Bệnh án đã có hóa đơn chưa bị hủy. '
                    'Không thể thêm dịch vụ.'
                )

            chi_tiet = form.save(commit=False)

            # Khóa dịch vụ để lấy giá tại thời điểm thêm.
            dich_vu = DichVu.objects.select_for_update().get(
                pk=chi_tiet.dich_vu_id
            )

            chi_tiet.benh_an = benh_an
            chi_tiet.dich_vu = dich_vu

            # Lưu đơn giá tại thời điểm sử dụng dịch vụ.
            chi_tiet.don_gia_ap_dung = dich_vu.don_gia

            chi_tiet.save()

        messages.success(
            request,
            'Thêm dịch vụ vào bệnh án thành công.'
        )

    except ValueError as e:
        messages.error(
            request,
            str(e)
        )

    except PermissionDenied:
        raise

    except Exception:
        messages.error(
            request,
            'Có lỗi xảy ra khi thêm dịch vụ. Vui lòng thử lại.'
        )

    return redirect(
        'medical:detail',
        pk=pk
    )
