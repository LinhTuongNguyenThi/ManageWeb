
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from .forms import OwnerForm, ThuCungForm
from .models import ChuNuoi, ThuCung


@login_required(login_url='accounts:login')
def owner_profile_view(request):

    profile = request.user.profile

    if profile.role != 'CUSTOMER':
        messages.warning(
            request,
            'Bạn không có quyền truy cập chức năng hồ sơ chủ nuôi.'
        )
        return redirect('dashboard')

    owner = ChuNuoi.objects.filter(profile=profile).first()

    if owner and owner.is_archived:
        messages.warning(
            request,
            'Hồ sơ chủ nuôi đã được lưu trữ. Vui lòng liên hệ quản trị viên.'
        )
        return redirect('dashboard')

    if request.method == 'POST':
        form = OwnerForm(request.POST, instance=owner)

        if form.is_valid():
            owner = form.save(commit=False)
            owner.profile = profile
            owner.save()

            messages.success(
                request,
                'Lưu hồ sơ chủ nuôi thành công!'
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
