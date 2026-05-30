import os
import sys
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')
django.setup()

from apps.users.models import User
from apps.provider.models import Technician

DUMMY_IMAGE_URL = "https://roadhero-uploads-prod.s3.amazonaws.com/test-seeds/Screenshot_20260506_092926.png"

TECH_NAMES = [
    "Abebe Kebede", "Dawit Bekele", "Henok Tadesse", "Yosef Mengistu",
    "Robel Hailu", "Samuel Alemu", "Bereket Girma", "Elias getachew",
    "Biniyam Assefa", "Nahom Tesfaye", "Ezra Demissie", "Abel Yilma"
]

def clear_old_seeds():
    # Only remove users created by this script prefix
    phones = [f"+251977{str(i).zfill(6)}" for i in range(100)]
    User.objects.filter(phone_number__in=phones).delete()

def seed():
    print("Clearing old technician seeds...")
    clear_old_seeds()

    providers = User.objects.filter(
        role=User.Role.SERVICE_PROVIDER,
        phone_number__startswith="+251999"
    )

    if not providers.exists():
        print("No seeded providers found (expected +251999...). Exiting.")
        return

    print(f"Found {providers.count()} providers to populate.")
    
    tech_counter = 0

    for provider in providers:
        for _ in range(3):
            tech_phone = f"+251977{str(tech_counter).zfill(6)}"
            tech_name = random.choice(TECH_NAMES) + f" {tech_counter}"
            
            # 1. Create User
            user = User.objects.create_user(
                phone_number=tech_phone,
                password="Password123!",
                full_name=tech_name,
                role=User.Role.TECHNICIAN,
                is_verified=True,
                profile_picture_url=DUMMY_IMAGE_URL
            )
            
            # 2. Create Technician Profile
            Technician.objects.create(
                provider=provider,
                user=user,
                full_name=tech_name,
                phone_number=tech_phone,
                assigned_vehicle_plate=f"B-{random.randint(10000, 99999)}",
                specialties=["general_mechanic", random.choice(["towing", "electrician", "tire_change"])],
                photo_url=DUMMY_IMAGE_URL,
                rating=round(random.uniform(3.5, 5.0), 1),
                jobs_completed=random.randint(2, 50),
                is_active=True
            )
            tech_counter += 1

        print(f"Added 3 technicians to provider {provider.full_name}")

    print(f"✅ Successfully seeded {tech_counter} technicians for {providers.count()} providers.")

if __name__ == '__main__':
    seed()
