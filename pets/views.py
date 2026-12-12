
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Q, Count
from django.core.paginator import Paginator
from django.db import transaction


from .forms import OwnerForm, ThuCungForm
from .models import ChuNuoi, ThuCung
from accounts.models import Profile


# =====================================================
# KIỂM TRA QUYỀN QUẢN LÝ KHÁCH HÀNG
# =====================================================

def can_manage_customers(user):
    if not user.is_authenticated:
        return False

    try:
        return user.profile.role in ['ADMIN', 'RECEPTIONIST']
    except Profile.DoesNotExist:
        return False


# =====================================================
# HỒ SƠ CHỦ NUÔI
# =====================================================


@login_required(login_url='accounts:login')
def owner_profile_view(request):

    profile = request.user.profile

    if profile.role != 'CUSTOMER':
        messages.warning(
            request,
            'Bạn không có quyền truy cập chức năng hồ sơ chủ nuôi.'
        )
        return redirect('dashboard')

    owner = ChuNuoi.objects.filter(
        profile=profile
    ).first()

    if owner and owner.is_archived:
        messages.warning(
            request,
            'Hồ sơ chủ nuôi đã được lưu trữ. '
            'Vui lòng liên hệ quản trị viên.'
        )
        return redirect('dashboard')

    if request.method == 'POST':
        form = OwnerForm(
            request.POST,
            instance=owner
        )

        if form.is_valid():
            with transaction.atomic():

                owner = form.save(commit=False)
                owner.profile = profile
                owner.save()

                # Đồng bộ thông tin với tài khoản User
                user = request.user
                user.first_name = owner.ho_ten
                user.email = owner.email or ''
                user.save(
                    update_fields=['first_name', 'email']
                )

            messages.success(
                request,
                'Cập nhật hồ sơ cá nhân thành công!'
            )

            return redirect('pets:owner_profile')

    else:
        form = OwnerForm(instance=owner)

    return render(
        request,
        'pets/owner_form.html',
        {
            'form': form,
            'owner': owner,
        }
    )



# =====================================================
# DANH SÁCH THÚ CƯNG CỦA KHÁCH HÀNG
# =====================================================

@login_required(login_url='accounts:login')
def pet_list_view(request):

    profile = request.user.profile

    if profile.role != 'CUSTOMER':
        messages.warning(
            request,
            'Bạn không có quyền truy cập danh sách thú cưng.'
        )
        return redirect('dashboard')

    owner = ChuNuoi.objects.filter(profile=profile).first()

    if not owner:
        messages.warning(
            request,
            'Vui lòng hoàn thiện hồ sơ chủ nuôi trước.'
        )
        return redirect('pets:owner_profile')

    if owner.is_archived:
        messages.warning(
            request,
            'Hồ sơ chủ nuôi đã được lưu trữ.'
        )
        return redirect('dashboard')

    pets = ThuCung.objects.filter(
        chu_nuoi=owner,
        is_archived=False
    ).order_by('ma_thu_cung')

    return render(
        request,
        'pets/pet_list.html',
        {
            'owner': owner,
            'pets': pets,
        }
    )


# =====================================================
# THÊM THÚ CƯNG
# =====================================================

@login_required(login_url='accounts:login')
def pet_create_view(request):

    profile = request.user.profile

    if profile.role != 'CUSTOMER':
        messages.warning(
            request,
            'Bạn không có quyền thêm thú cưng.'
        )
        return redirect('dashboard')

    owner = ChuNuoi.objects.filter(profile=profile).first()

    if not owner:
        messages.warning(
            request,
            'Vui lòng hoàn thiện hồ sơ chủ nuôi trước.'
        )
        return redirect('pets:owner_profile')

    if owner.is_archived:
        messages.warning(
            request,
            'Hồ sơ chủ nuôi đã được lưu trữ. Không thể thêm thú cưng.'
        )
        return redirect('dashboard')

    if request.method == 'POST':
        form = ThuCungForm(request.POST)

        if form.is_valid():
            pet = form.save(commit=False)
            pet.chu_nuoi = owner
            pet.save()

            messages.success(
                request,
                'Thêm thú cưng thành công!'
            )

            return redirect('pets:pet_list')

    else:
        form = ThuCungForm()

    return render(
        request,
        'pets/pet_form.html',
        {
            'form': form,
            'owner': owner,
        }
    )


# =====================================================
# CHỈNH SỬA THÚ CƯNG
# =====================================================

@login_required(login_url='accounts:login')
def pet_update_view(request, pk):

    profile = request.user.profile

    if profile.role != 'CUSTOMER':
        messages.warning(
            request,
            'Bạn không có quyền chỉnh sửa thú cưng.'
        )
        return redirect('dashboard')

    owner = ChuNuoi.objects.filter(profile=profile).first()

    if not owner:
        messages.warning(
            request,
            'Vui lòng hoàn thiện hồ sơ chủ nuôi trước.'
        )
        return redirect('pets:owner_profile')

    if owner.is_archived:
        messages.warning(
            request,
            'Hồ sơ chủ nuôi đã được lưu trữ.'
        )
        return redirect('dashboard')

    pet = get_object_or_404(
        ThuCung,
        pk=pk,
        chu_nuoi=owner,
        is_archived=False
    )

    if request.method == 'POST':
        form = ThuCungForm(request.POST, instance=pet)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Cập nhật thông tin thú cưng thành công!'
            )

            return redirect('pets:pet_list')

    else:
        form = ThuCungForm(instance=pet)

    return render(
        request,
        'pets/pet_form.html',
        {
            'form': form,
            'owner': owner,
            'pet': pet
        }
    )


# =====================================================
# DANH SÁCH QUẢN LÝ KHÁCH HÀNG
# =====================================================

@login_required(login_url='accounts:login')
@user_passes_test(can_manage_customers, login_url='accounts:login')
def customer_list_view(request):

    customers = ChuNuoi.objects.filter(
        is_archived=False
    ).select_related(
        'profile'
    ).annotate(
        active_pet_count=Count(
            'thu_cungs',
            filter=Q(thu_cungs__is_archived=False)
        )
    ).order_by('ma_chu_nuoi')

    # Tìm kiếm khách hàng
    keyword = request.GET.get('q', '').strip()

    if keyword:
        customers = customers.filter(
            Q(ho_ten__icontains=keyword) |
            Q(so_dien_thoai__icontains=keyword) |
            Q(email__icontains=keyword)
        )

    # Phân trang: 10 khách hàng mỗi trang
    paginator = Paginator(customers, 10)

    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        'customers/customer_list.html',
        {
            'customers': page_obj,
            'page_obj': page_obj,
            'keyword': keyword,
        }
    )


# =====================================================
# THÊM KHÁCH HÀNG
# =====================================================

@login_required(login_url='accounts:login')
@user_passes_test(can_manage_customers, login_url='accounts:login')
def customer_create_view(request):

    if request.method == 'POST':
        form = OwnerForm(request.POST)

        if form.is_valid():
            customer = form.save(commit=False)

            # Khách hàng được tạo từ trang quản lý
            # chưa nhất thiết phải có tài khoản đăng nhập
            customer.profile = None
            customer.save()

            messages.success(
                request,
                'Thêm khách hàng thành công!'
            )

            return redirect('pets:customer_list')

    else:
        form = OwnerForm()

    return render(
        request,
        'customers/customer_form.html',
        {
            'form': form,
            'page_title': 'Thêm khách hàng',
            'button_text': 'Thêm khách hàng',
        }
    )


# =====================================================
# CHỈNH SỬA KHÁCH HÀNG
# =====================================================

@login_required(login_url='accounts:login')
@user_passes_test(can_manage_customers, login_url='accounts:login')
def customer_update_view(request, pk):

    customer = get_object_or_404(
        ChuNuoi,
        pk=pk,
        is_archived=False
    )

    if request.method == 'POST':
        form = OwnerForm(
            request.POST,
            instance=customer
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                'Cập nhật thông tin khách hàng thành công!'
            )

            return redirect('pets:customer_list')

    else:
        form = OwnerForm(instance=customer)

    return render(
        request,
        'customers/customer_form.html',
        {
            'form': form,
            'customer': customer,
            'page_title': 'Chỉnh sửa khách hàng',
            'button_text': 'Lưu thay đổi',
        }
    )


# =====================================================
# CHI TIẾT KHÁCH HÀNG
# =====================================================

@login_required(login_url='accounts:login')
@user_passes_test(can_manage_customers, login_url='accounts:login')
def customer_detail_view(request, pk):

    customer = get_object_or_404(
        ChuNuoi,
        pk=pk,
        is_archived=False
    )

    pets = customer.thu_cungs.filter(
        is_archived=False
    ).order_by('ma_thu_cung')

    return render(
        request,
        'customers/customer_detail.html',
        {
            'customer': customer,
            'pets': pets,
        }
    )
