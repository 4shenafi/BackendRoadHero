"""
Django management command: seed_providers
Seeds 20 professional garage providers around Akaki Kality, Addis Ababa.
All providers get complete profiles, verified status, and spare parts inventory.

Usage:
    python manage.py seed_providers          # Seed 20 providers
    python manage.py seed_providers --flush  # Clear and re-seed
"""

import os
import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.contrib.gis.geos import Point
from django.utils import timezone


class Command(BaseCommand):
    help = "Seed 20 professional garage providers around Akaki Kality with complete profiles"

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete existing seeded providers before inserting.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        flush = options["flush"]

        # First ensure reference data exists
        self._ensure_reference_data()

        # Seed the providers
        self._seed_providers(flush)

        self.stdout.write(self.style.SUCCESS("\n✅ All 20 providers seeded successfully!"))

    def _ensure_reference_data(self):
        """Ensure categories and other reference data exist."""
        from apps.services.models import ServiceCategory
        from apps.inventory.models import SparePartCategory
        from apps.subscriptions.models import SubscriptionPlan

        # Create default subscription plan if not exists
        SubscriptionPlan.objects.get_or_create(
            name="Professional Monthly",
            defaults={
                "price": 1200,
                "duration_days": 30,
                "description": "Professional plan for established garages",
                "features": ["receive_requests", "full_dashboard", "unlimited_technicians"],
                "is_active": True,
            },
        )

        # Ensure service categories exist
        if ServiceCategory.objects.count() == 0:
            self.stdout.write(self.style.WARNING("Run 'python manage.py seed_data' first for categories"))

        self.stdout.write("  📋 Reference data check complete")

    def _seed_providers(self, flush):
        """Seed 20 providers around Akaki Kality."""
        from apps.users.models import User, ProviderProfile
        from apps.inventory.models import SparePart, SparePartCategory
        from apps.services.models import ServiceCategory
        from apps.subscriptions.models import SubscriptionPlan, ProviderSubscription

        if flush:
            # Delete seeded providers (identified by specific phone pattern)
            User.objects.filter(phone_number__startswith="+2519110").delete()
            self.stdout.write("  🗑️  Flushed existing seeded providers")

        # Media files to use (repeating from Seed-Media)
        media_files = [
            "Ai_based_Image_Classification_–_Advanced_Course_Material_1.pdf",
            "Api_Testing_&_Monitoring_System_–_Exam_Preparation_Notes.pdf",
            "Screenshot_20260524_131909.png",
            "Screenshot_20260527_231017.png",
        ]

        # 20 Professional Garages around Akaki Kality
        GARAGES = [
            {
                "business_name": "Akaki Kality Auto Workshop",
                "full_name": "Abebe Kebede",
                "address": "Akaki Kality, Behind Textile Factory, Addis Ababa",
                "phone": "+251911000001",
                "specialties": ["towing", "general_repair", "engine_diagnostics"],
            },
            {
                "business_name": "Kality Premium Garage",
                "full_name": "Kebede Bekele",
                "address": "Akaki Kality, Near Kality Roundabout, Addis Ababa",
                "phone": "+251911000002",
                "specialties": ["toyota", "nissan", "hyundai", "brake_repair"],
            },
            {
                "business_name": "Ethiopia Auto Service Center",
                "full_name": "Yohannes Tadesse",
                "address": "Akaki Kality, Industrial Zone Area, Addis Ababa",
                "phone": "+251911000003",
                "specialties": ["electrical_repair", "battery", "ac_repair"],
            },
            {
                "business_name": "Kality Express Motors",
                "full_name": "Tadesse Hailu",
                "address": "Akaki Kality, Chinese Road, Addis Ababa",
                "phone": "+251911000004",
                "specialties": ["tire_change", "wheel_alignment", "suspension"],
            },
            {
                "business_name": "Abyssinia Car Care",
                "full_name": "Hailu Mohammed",
                "address": "Akaki Kality, Near Tena Tabia Church, Addis Ababa",
                "phone": "+251911000005",
                "specialties": ["oil_change", "transmission", "general_repair"],
            },
            {
                "business_name": "Kality Heavy Duty Garage",
                "full_name": "Mohammed Ahmed",
                "address": "Akaki Kality, Truck Terminal Area, Addis Ababa",
                "phone": "+251911000006",
                "specialties": ["truck_repair", "diesel_engines", "hydraulics"],
            },
            {
                "business_name": "Horn of Africa Auto",
                "full_name": "Ahmed Ali",
                "address": "Akaki Kality, Peacock Area, Addis Ababa",
                "phone": "+251911000007",
                "specialties": ["body_work", "paint", "dent_repair"],
            },
            {
                "business_name": "Kality Hybrid & EV Center",
                "full_name": "Ali Yusuf",
                "address": "Akaki Kality, Near Total Gas Station, Addis Ababa",
                "phone": "+251911000008",
                "specialties": ["hybrid_service", "ev_service", "battery_diagnostics"],
            },
            {
                "business_name": "Tewodros Auto Garage",
                "full_name": "Yusuf Dawit",
                "address": "Akaki Kality, Gergi Area, Addis Ababa",
                "phone": "+251911000009",
                "specialties": ["mazda", "toyota", "suzuki", "general_repair"],
            },
            {
                "business_name": "Sheger Car Maintenance",
                "full_name": "Dawit Solomon",
                "address": "Akaki Kality, Lafto Area, Addis Ababa",
                "phone": "+251911000010",
                "specialties": ["kia", "hyundai", "suzuki", "oil_change"],
            },
            {
                "business_name": "Kality Tire & Auto Center",
                "full_name": "Solomon Girma",
                "address": "Akaki Kality, Main Road, Addis Ababa",
                "phone": "+251911000011",
                "specialties": ["tire_change", "tire_sales", "wheel_balancing"],
            },
            {
                "business_name": "Girma Auto Diagnostic",
                "full_name": "Girma Belete",
                "address": "Akaki Kality, Behind Meskel Square Extension, Addis Ababa",
                "phone": "+251911000012",
                "specialties": ["engine_diagnostics", "ecu_repair", "electrical"],
            },
            {
                "business_name": "Kality Mercedes Specialist",
                "full_name": "Belete Alemu",
                "address": "Akaki Kality, Luxury Car Zone, Addis Ababa",
                "phone": "+251911000013",
                "specialties": ["mercedes", "bmw", "audi", "luxury_cars"],
            },
            {
                "business_name": "Alemu Transmission Shop",
                "full_name": "Alemu Getachew",
                "address": "Akaki Kality, Near Chinese Factory, Addis Ababa",
                "phone": "+251911000014",
                "specialties": ["transmission", "clutch_repair", "differential"],
            },
            {
                "business_name": "Getachew Radiator Service",
                "full_name": "Getachew Wondimu",
                "address": "Akaki Kality, Workshop Area, Addis Ababa",
                "phone": "+251911000015",
                "specialties": ["radiator", "cooling_system", "ac_service"],
            },
            {
                "business_name": "Kality Brake & Suspension",
                "full_name": "Wondimu Desta",
                "address": "Akaki Kality, Industrial Park Road, Addis Ababa",
                "phone": "+251911000016",
                "specialties": ["brake_system", "suspension", "steering"],
            },
            {
                "business_name": "Desta Auto Parts & Service",
                "full_name": "Desta Fikadu",
                "address": "Akaki Kality, Parts Market Area, Addis Ababa",
                "phone": "+251911000017",
                "specialties": ["spare_parts", "general_repair", "fast_service"],
            },
            {
                "business_name": "Fikadu Toyota Specialist",
                "full_name": "Fikadu Birhanu",
                "address": "Akaki Kality, Corolla Street, Addis Ababa",
                "phone": "+251911000018",
                "specialties": ["toyota", "lexus", "hybrid"],
            },
            {
                "business_name": "Birhanu Auto Electric",
                "full_name": "Birhanu Tefera",
                "address": "Akaki Kality, Electrical Zone, Addis Ababa",
                "phone": "+251911000019",
                "specialties": ["auto_electric", "battery", "alternator", "starter"],
            },
            {
                "business_name": "Tefera General Garage",
                "full_name": "Tefera Haile",
                "address": "Akaki Kality, Central Commercial Area, Addis Ababa",
                "phone": "+251911000020",
                "specialties": ["all_brands", "general_repair", "maintenance"],
            },
        ]

        # Base coordinates for Akaki Kality (approximate center)
        # Addis Ababa: 9.03°N, 38.74°E
        # Akaki Kality is southeast of the center
        BASE_LAT = 8.95
        BASE_LNG = 38.75

        # Spare parts data to create for each provider
        SPARE_PARTS_DATA = [
            # Engine Parts
            {"name": "Toyota Oil Filter", "category": "Filters", "price": 350, "quantity": 50},
            {"name": "Bosch Spark Plugs (Set of 4)", "category": "Ignition", "price": 800, "quantity": 30},
            {"name": "Engine Air Filter - Corolla", "category": "Filters", "price": 450, "quantity": 40},
            {"name": "Timing Belt Kit", "category": "Belts & Hoses", "price": 2500, "quantity": 20},
            {"name": "Engine Mount - Front", "category": "Engine Parts", "price": 1800, "quantity": 15},
            # Brake System
            {"name": "Brake Pads - Front (Toyota)", "category": "Brake System", "price": 1200, "quantity": 35},
            {"name": "Brake Pads - Rear (Universal)", "category": "Brake System", "price": 900, "quantity": 40},
            {"name": "Brake Disc - Front", "category": "Brake System", "price": 2200, "quantity": 20},
            {"name": "Brake Fluid DOT 4", "category": "Fluids & Lubricants", "price": 450, "quantity": 60},
            # Tires & Wheels
            {"name": "Tire 195/65R15 - Economy", "category": "Tires & Wheels", "price": 4500, "quantity": 25},
            {"name": "Tire 205/55R16 - Premium", "category": "Tires & Wheels", "price": 6500, "quantity": 20},
            {"name": "Alloy Rim 15 inch", "category": "Tires & Wheels", "price": 3500, "quantity": 16},
            {"name": "Wheel Bearing - Front", "category": "Tires & Wheels", "price": 850, "quantity": 30},
            # Battery & Electrical
            {"name": "Car Battery 12V 60Ah", "category": "Battery & Electrical", "price": 8500, "quantity": 12},
            {"name": "Car Battery 12V 45Ah (Small)", "category": "Battery & Electrical", "price": 5500, "quantity": 15},
            {"name": "Alternator - Toyota", "category": "Battery & Electrical", "price": 12500, "quantity": 8},
            {"name": "Starter Motor - Rebuilt", "category": "Battery & Electrical", "price": 8500, "quantity": 10},
            # Suspension
            {"name": "Shock Absorber - Front", "category": "Suspension", "price": 3200, "quantity": 20},
            {"name": "Shock Absorber - Rear", "category": "Suspension", "price": 2800, "quantity": 20},
            {"name": "Coil Spring - Front", "category": "Suspension", "price": 2200, "quantity": 15},
            {"name": "Control Arm - Lower", "category": "Suspension", "price": 2800, "quantity": 12},
            # Cooling System
            {"name": "Radiator - Toyota Corolla", "category": "Cooling System", "price": 9500, "quantity": 8},
            {"name": "Water Pump", "category": "Cooling System", "price": 3200, "quantity": 15},
            {"name": "Thermostat", "category": "Cooling System", "price": 650, "quantity": 35},
            {"name": "Coolant 1L (Ready to Use)", "category": "Cooling System", "price": 450, "quantity": 50},
            # AC & Heating
            {"name": "AC Compressor - Rebuilt", "category": "AC & Heating", "price": 15000, "quantity": 6},
            {"name": "AC Condenser", "category": "AC & Heating", "price": 6500, "quantity": 10},
            {"name": "AC Filter / Cabin Filter", "category": "Filters", "price": 550, "quantity": 45},
            {"name": "AC Gas R134a (500g)", "category": "AC & Heating", "price": 1200, "quantity": 30},
            # Transmission
            {"name": "Clutch Kit - Complete", "category": "Transmission", "price": 8500, "quantity": 10},
            {"name": "Clutch Disc Only", "category": "Transmission", "price": 3500, "quantity": 15},
            {"name": "Transmission Fluid 1L", "category": "Fluids & Lubricants", "price": 750, "quantity": 40},
            {"name": "CV Joint - Outer", "category": "Transmission", "price": 2800, "quantity": 20},
            # Body & Lights
            {"name": "Headlight Assembly - LH", "category": "Lights & Bulbs", "price": 4500, "quantity": 12},
            {"name": "Headlight Assembly - RH", "category": "Lights & Bulbs", "price": 4500, "quantity": 12},
            {"name": "Bumper - Front (Corolla)", "category": "Body Parts", "price": 5500, "quantity": 8},
            {"name": "Side Mirror - Electric", "category": "Body Parts", "price": 2800, "quantity": 15},
            # Fluids & Maintenance
            {"name": "Engine Oil 5W-30 (4L)", "category": "Fluids & Lubricants", "price": 2800, "quantity": 40},
            {"name": "Engine Oil 10W-40 (4L)", "category": "Fluids & Lubricants", "price": 2200, "quantity": 50},
            {"name": "Gear Oil 80W-90 (1L)", "category": "Fluids & Lubricants", "price": 550, "quantity": 35},
            {"name": "Power Steering Fluid", "category": "Fluids & Lubricants", "price": 450, "quantity": 30},
        ]

        # Get service categories
        all_categories = list(ServiceCategory.objects.all())
        selected_cats = [
            cat for cat in all_categories
            if cat.name in [
                "Towing Service", "Tire Change", "Battery Jump Start", "General Repair",
                "Engine Diagnostics", "Oil Change", "Brake Repair", "Electrical Repair",
                "AC Repair", "Transmission Repair", "Suspension & Steering", "Radiator Service",
                "Body Work & Paint", "Wheel Alignment", "Clutch Repair", "Hybrid/EV Service",
            ]
        ]

        if not selected_cats:
            selected_cats = all_categories[:10] if all_categories else []

        # Get spare part categories
        sp_categories = {c.name: c for c in SparePartCategory.objects.all()}

        # Get subscription plan
        plan = SubscriptionPlan.objects.filter(name="Professional Monthly").first()
        if not plan:
            plan = SubscriptionPlan.objects.first()

        created_count = 0

        for idx, garage in enumerate(GARAGES, 1):
            # Check if user already exists
            if User.objects.filter(phone_number=garage["phone"]).exists():
                self.stdout.write(f"  ⚠️  Provider {garage['business_name']} already exists, skipping")
                continue

            # Create user
            user = User.objects.create_user(
                phone_number=garage["phone"],
                password="Provider@123",  # Default password
                full_name=garage["full_name"],
                role=User.Role.SERVICE_PROVIDER,
                is_verified=True,
            )

            # Generate random location around Akaki Kality
            # Small random offsets (-0.02 to +0.02 degrees = ~2km)
            lat_offset = random.uniform(-0.02, 0.02)
            lng_offset = random.uniform(-0.02, 0.02)
            location = Point(
                BASE_LNG + lng_offset,
                BASE_LAT + lat_offset,
                srid=4326
            )

            # Create provider profile
            profile = ProviderProfile.objects.create(
                user=user,
                business_name=garage["business_name"],
                address=garage["address"],
                location=location,
                verification_status=ProviderProfile.VerificationStatus.APPROVED,
                onboarding_step=4,  # Complete
                tin_number=f"TIN{random.randint(100000000, 999999999)}",
                public_phone=garage["phone"],
                service_specializations=garage["specialties"],
                # Use media files (repeating)
                business_license_url=f"/seed-media/{media_files[idx % len(media_files)]}",
                tin_certificate_url=f"/seed-media/{media_files[(idx + 1) % len(media_files)]}",
                owner_id_url=f"/seed-media/{media_files[(idx + 2) % len(media_files)]}",
            )

            # Assign random service categories (5-8 categories)
            num_cats = random.randint(5, min(8, len(selected_cats)))
            profile.service_categories.set(random.sample(selected_cats, num_cats))

            # Create subscription
            if plan:
                ProviderSubscription.objects.create(
                    provider=user,
                    plan=plan,
                    status=ProviderSubscription.Status.ACTIVE,
                    start_date=timezone.now(),
                    end_date=timezone.now() + timezone.timedelta(days=30),
                )

            # Create spare parts inventory
            num_parts = random.randint(20, 35)  # Each provider gets 20-35 parts
            selected_parts = random.sample(SPARE_PARTS_DATA, min(num_parts, len(SPARE_PARTS_DATA)))

            for part_data in selected_parts:
                category = sp_categories.get(part_data["category"])
                if category:
                    # Vary price by +/- 15% for realism
                    price_var = random.uniform(0.85, 1.15)
                    final_price = int(part_data["price"] * price_var)

                    SparePart.objects.create(
                        provider=user,
                        category=category,
                        name=part_data["name"],
                        sku=f"SKU-{random.randint(10000, 99999)}",
                        price=final_price,
                        unit_cost=int(final_price * 0.6),  # 40% margin
                        quantity=part_data["quantity"],
                        low_stock_threshold=random.randint(3, 8),
                        is_active=True,
                    )

            created_count += 1
            self.stdout.write(f"  ✅ {idx}. {garage['business_name']} - {len(selected_parts)} parts")

        self.stdout.write(f"\n  📊 Created {created_count} providers with complete profiles")
        self.stdout.write(f"  🗺️  All locations: Around Akaki Kality, Addis Ababa (8.95°N, 38.75°E)")
        self.stdout.write(f"  📦 Each provider has 20-35 spare parts in inventory")
