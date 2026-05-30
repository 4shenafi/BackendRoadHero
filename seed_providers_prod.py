import os
import sys
import django
import random
import math
from datetime import timedelta
from decimal import Decimal

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')
django.setup()

from django.contrib.gis.geos import Point
from django.utils import timezone
from apps.users.models import User, ProviderProfile
from apps.services.models import ServiceCategory
from apps.inventory.models import SparePart, SparePartCategory

TARGET_LAT = 8.881880
TARGET_LNG = 38.809006

DUMMY_IMAGE_URL = "https://roadhero-uploads-prod.s3.amazonaws.com/test-seeds/Screenshot_20260506_092926.png"
DUMMY_DOC_URL = "https://roadhero-uploads-prod.s3.amazonaws.com/test-seeds/History%20Model%20Exam%20Grade%2012.pdf"

GARAGE_NAMES = [
    "Ethio Rapid Motors", "Apex Auto Repair", "Sheger Mechanics", 
    "Addis Towing & Garage", "Unity Car Service", "Reliable Auto Fix",
    "Bole Express Garage", "Kaleb Auto Center", "Pioneer Auto Repairs",
    "Global Car Clinic", "Prime Motor Works", "Highway Star Mechanics",
    "Elite Roadside Support", "Fast Lane Autos", "Metropolitan Garage",
    "Lion Core Automotive", "Blue Nile Motors", "A1 Addis Mechanics",
    "Continental Car Shop", "Zemen Advanced Auto"
]

SPARE_PART_TEMPLATES = [
    ("Brake Pad Set", "High friction quality", 1500, 3500),
    ("Spark Plugs (4-pack)", "Iridium", 800, 1600),
    ("Engine Oil (5L)", "Synthetic 5W-30", 1200, 2400),
    ("Alternator Assembly", "Oem replacement", 5000, 12000),
    ("Battery 12V", "Maintenance free", 3000, 6500),
    ("Fuel Filter", "Standard fitment", 400, 950),
    ("Air Filter", "Cabin intake filter", 300, 750),
    ("Timing Belt", "Heavy duty rubber", 2000, 4800),
    ("Radiator Hose", "Heavy duty silicone", 500, 1200),
    ("Windshield Wipers", "All weather blade", 300, 800),
    ("Starter Motor", "Refurbished assembly", 4000, 8500),
    ("Clutch Kit", "Includes release bearing", 4500, 10500),
    ("Shock Absorbers (Front)", "Gas-charged", 2500, 6000),
    ("Tie Rod End", "Steering component", 800, 1800),
    ("Wheel Bearing", "Hub assembly", 1200, 2800),
    ("Headlight Bulb (LED)", "6000K white", 600, 1500),
    ("Water Pump", "Cooling system", 1500, 3200),
    ("Transmission Fluid (1L)", "ATF formulation", 400, 900),
    ("O2 Sensor", "Emission control", 1200, 2600),
    ("Serpentine Belt", "Accessory drive", 900, 1900),
    ("Ignition Coil", "Direct fit", 1100, 2500),
    ("Brake Rotor", "Vented disc", 2200, 4500),
    ("Coolant (Gallon)", "Pre-mixed antifreeze", 600, 1300),
    ("Thermostat", "180 degree", 400, 950),
    ("CV Joint Boot", "Outer standard", 300, 700)
]

def generate_random_point(center_lat, center_lng, distance_km):
    # Rough approximation: 1 degree latitude ~ 111.32 km
    # 1 degree longitude ~ 111.32 * cos(lat) km
    radius_deg = distance_km / 111.32
    angle = random.uniform(0, 2 * math.pi)
    
    delta_lat = radius_deg * math.sin(angle)
    delta_lng = (radius_deg * math.cos(angle)) / math.cos(math.radians(center_lat))
    
    return center_lat + delta_lat, center_lng + delta_lng

def clear_old_seeds():
    phones = [f"+251999{str(i).zfill(6)}" for i in range(20)]
    User.objects.filter(phone_number__in=phones).delete()

def seed():
    print("Clearing old seed data...")
    clear_old_seeds()

    # Get or create categories
    service_cats = list(ServiceCategory.objects.filter(is_active=True))
    if not service_cats:
        print("Creating mock service category...")
        cat = ServiceCategory.objects.create(name="General Mechanic", is_active=True)
        service_cats.append(cat)
        
    part_cat, _ = SparePartCategory.objects.get_or_create(
        name="General Auto Parts",
        description="Standard automotive replacement parts."
    )
    
    print(f"Creating 20 Providers around Lat: {TARGET_LAT}, Lng: {TARGET_LNG}...")
    
    for i in range(20):
        # 10 Near (0.5 to 3.5 km), 10 Far (8 to 22 km)
        if i < 10:
            dist = random.uniform(0.5, 3.5)
        else:
            dist = random.uniform(8.0, 22.0)
            
        p_lat, p_lng = generate_random_point(TARGET_LAT, TARGET_LNG, dist)
        
        phone = f"+251999{str(i).zfill(6)}"
        business_name = GARAGE_NAMES[i]
        
        # 1. Create User
        user = User.objects.create_user(
            phone_number=phone,
            password="Password123!",
            full_name=f"{business_name} Admin",
            role=User.Role.SERVICE_PROVIDER,
            is_verified=True,
            profile_picture_url=DUMMY_IMAGE_URL
        )
        
        # 2. Update ProviderProfile
        profile = user.provider_profile
        profile.business_name = business_name
        profile.location = Point(p_lng, p_lat, srid=4326)
        profile.address = "VRM5+6M7 Area, Addis Ababa"
        profile.verification_status = ProviderProfile.VerificationStatus.APPROVED
        profile.subscription_status = ProviderProfile.SubscriptionStatus.ACTIVE
        profile.subscription_end_date = timezone.now() + timedelta(days=365)
        profile.tin_number = f"TIN-{random.randint(10000000, 99999999)}"
        profile.business_license_url = DUMMY_DOC_URL
        profile.tin_certificate_url = DUMMY_DOC_URL
        profile.owner_id_url = DUMMY_DOC_URL
        profile.public_phone = f"+251988{str(i).zfill(6)}"
        profile.address_instructions = "Located along the main road. Look for the large signage."
        profile.gallery_urls = [DUMMY_IMAGE_URL]
        profile.is_online = True
        profile.coverage_radius_km = Decimal("25.00")
        profile.rating_avg = Decimal(str(round(random.uniform(3.8, 5.0), 1)))
        profile.rating_count = random.randint(5, 120)
        profile.service_bay_count = random.randint(1, 5)
        profile.staff_count = random.randint(2, 10)
        profile.onboarding_step = 4
        
        # Add random service categories
        selected_cats = random.sample(service_cats, min(len(service_cats), 3))
        profile.save()
        profile.service_categories.set(selected_cats)
        
        # 3. Add 20 Spare Parts
        parts_to_add = random.sample(SPARE_PART_TEMPLATES, 20)
        for part_name, desc, min_price, max_price in parts_to_add:
            qty = random.randint(0, 50) # Some might be out of stock
            cost = random.randint(min_price, max_price)
            # 20% markup
            price = cost * 1.2
            
            SparePart.objects.create(
                provider=user,
                category=part_cat,
                name=part_name,
                sku=f"SKU-{random.randint(1000, 9999)}",
                price=Decimal(str(round(price, 2))),
                unit_cost=Decimal(str(round(cost, 2))),
                quantity=qty,
                low_stock_threshold=3,
                description=desc,
                is_active=True,
                last_restocked_at=timezone.now() - timedelta(days=random.randint(1, 30))
            )
            
        print(f"Created '{business_name}' at {round(dist, 1)}km with 20 spare parts.")

    print("\n✅ Seed completed successfully! Created 20 providers with 400 total spare parts.")

if __name__ == '__main__':
    seed()
