
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Profile, LeTan, BacSi
from pets.models import ThuCung


print("\n========== KIEM TRA TAI KHOAN ==========")

for username in ['letan01', 'bacsiminh']:
    try:
        profile = Profile.objects.select_related('user').get(
            user__username=username
        )

        print("\nTai khoan:", username)
        print("Role:", profile.role)
        print("Profile ID:", profile.pk)
        print("Archived:", profile.is_archived)
        print("Active:", profile.user.is_active)

        if username == 'letan01':
            print(
                "Co ho so LeTan:",
                LeTan.objects.filter(profile=profile).exists()
            )

        if username == 'bacsiminh':
            print(
                "Co ho so BacSi:",
                BacSi.objects.filter(profile=profile).exists()
            )

    except Profile.DoesNotExist:
        print("\nKhong tim thay Profile:", username)


print("\n========== KIEM TRA THU CUNG ==========")

for pet in ThuCung.objects.select_related(
    'chu_nuoi__profile__user'
):
    print(
        "Thu cung:", pet.ten_thu_cung,
        "| Chu nuoi:", pet.chu_nuoi.ho_ten,
        "| Username:",
        pet.chu_nuoi.profile.user.username
        if pet.chu_nuoi.profile else "Chua lien ket Profile"
    )


print("\n========== KET THUC ==========")
