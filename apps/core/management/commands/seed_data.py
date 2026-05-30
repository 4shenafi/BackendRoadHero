"""
Django management command: seed_data
Seeds all reference/lookup tables with comprehensive, realistic data.

Usage:
    python manage.py seed_data          # Seed everything
    python manage.py seed_data --flush  # Clear existing data first, then seed
"""

from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Seed database with comprehensive reference data (car makes, models, service types, etc.)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete existing seed data before inserting.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        flush = options["flush"]

        self._seed_car_makes_and_models(flush)
        self._seed_service_categories(flush)
        self._seed_spare_part_categories(flush)
        self._seed_subscription_plans(flush)

        self.stdout.write(self.style.SUCCESS("\n✅ All seed data loaded successfully!"))

    # ──────────────────────────────────────────────────────────────
    # CAR MAKES & MODELS
    # ──────────────────────────────────────────────────────────────

    def _seed_car_makes_and_models(self, flush):
        from apps.users.models import CarMake, VehicleModel

        if flush:
            VehicleModel.objects.all().delete()
            CarMake.objects.all().delete()

        MAKES_AND_MODELS = {
            "Toyota": [
                "Corolla", "Camry", "Yaris", "Vitz", "RAV4", "Hilux", "Land Cruiser",
                "Land Cruiser Prado", "Fortuner", "Hiace", "Avanza", "Rush",
                "C-HR", "Corona", "Carina", "Probox", "Succeed", "Wish",
                "Noah", "Voxy", "Alphard", "Harrier", "FJ Cruiser",
            ],
            "Nissan": [
                "Sunny", "Tiida", "Note", "Juke", "X-Trail", "Pathfinder",
                "Patrol", "Navara", "NP300", "Qashqai", "Sentra",
                "Altima", "Maxima", "March", "Kicks", "Murano",
            ],
            "Hyundai": [
                "Tucson", "Santa Fe", "Accent", "Elantra", "Sonata",
                "i10", "i20", "i30", "Creta", "Kona", "Palisade",
                "Starex", "H-1", "Grand Starex", "Venue",
            ],
            "Kia": [
                "Sportage", "Sorento", "Rio", "Picanto", "Cerato",
                "Optima", "Seltos", "Carnival", "Stonic", "Soul",
                "K5", "Niro", "Telluride",
            ],
            "Suzuki": [
                "Swift", "Vitara", "Jimny", "Alto", "Dzire", "Ertiga",
                "S-Presso", "Baleno", "Ciaz", "Celerio", "XL7",
            ],
            "Honda": [
                "Civic", "Accord", "CR-V", "HR-V", "Fit", "Jazz",
                "City", "Vezel", "Pilot", "Odyssey", "Freed",
            ],
            "Mitsubishi": [
                "Outlander", "Pajero", "L200", "ASX", "Eclipse Cross",
                "Lancer", "Mirage", "Montero Sport", "Canter",
            ],
            "Isuzu": [
                "D-Max", "MU-X", "NQR", "NMR", "FRR", "FSR",
                "FVR", "ELF", "Forward",
            ],
            "Ford": [
                "Ranger", "Everest", "EcoSport", "Escape", "Explorer",
                "F-150", "Focus", "Fiesta", "Mustang", "Bronco",
            ],
            "Mercedes-Benz": [
                "C-Class", "E-Class", "S-Class", "GLE", "GLC",
                "A-Class", "B-Class", "CLA", "GLA", "GLS",
                "Sprinter", "Vito", "V-Class",
            ],
            "BMW": [
                "3 Series", "5 Series", "7 Series", "X1", "X3",
                "X5", "X6", "X7", "1 Series", "4 Series",
            ],
            "Volkswagen": [
                "Golf", "Polo", "Passat", "Tiguan", "Touareg",
                "T-Roc", "T-Cross", "Jetta", "Amarok", "Caddy",
            ],
            "Chevrolet": [
                "Spark", "Aveo", "Cruze", "Malibu", "Captiva",
                "Trailblazer", "Silverado", "Tahoe", "Equinox",
            ],
            "Peugeot": [
                "208", "308", "508", "2008", "3008", "5008",
                "Partner", "Expert", "Boxer",
            ],
            "Renault": [
                "Kwid", "Clio", "Megane", "Duster", "Captur",
                "Koleos", "Kadjar", "Logan",
            ],
            "Mazda": [
                "Mazda2", "Mazda3", "Mazda6", "CX-3", "CX-5",
                "CX-9", "CX-30", "BT-50",
            ],
            "Subaru": [
                "Forester", "Outback", "Impreza", "XV", "Legacy",
                "WRX", "Crosstrek", "Ascent",
            ],
            "Volvo": [
                "XC40", "XC60", "XC90", "S60", "S90", "V40", "V60",
            ],
            "Land Rover": [
                "Defender", "Discovery", "Range Rover", "Range Rover Sport",
                "Range Rover Evoque", "Range Rover Velar", "Freelander",
            ],
            "Jeep": [
                "Wrangler", "Grand Cherokee", "Cherokee", "Compass",
                "Renegade", "Gladiator",
            ],
            "Audi": [
                "A3", "A4", "A6", "A8", "Q3", "Q5", "Q7", "Q8",
            ],
            "Lexus": [
                "RX", "NX", "LX", "ES", "IS", "GX", "UX",
            ],
            "Chery": [
                "Tiggo 4", "Tiggo 7 Pro", "Tiggo 8 Pro", "Arrizo 5",
                "Arrizo 6 Pro", "QQ",
            ],
            "Geely": [
                "Coolray", "Emgrand", "Azkarra", "Okavango", "Starray",
            ],
            "BYD": [
                "Atto 3", "Han", "Tang", "Song Plus", "Seal", "Dolphin",
            ],
            "Great Wall": [
                "Haval H6", "Haval Jolion", "Wingle 5", "Wingle 7",
                "Poer", "Tank 300",
            ],
            "Lifan": [
                "X60", "X70", "520", "620", "Solano",
            ],
            "Sinotruk": [
                "HOWO A7", "HOWO T7H", "Steyr", "Sitrak",
            ],
            "Foton": [
                "Tunland", "Sauvana", "Aumark", "Auman",
            ],
            "FAW": [
                "Besturn X40", "Besturn T77", "J6", "J7",
            ],
            "Dongfeng": [
                "Glory 580", "AX7", "Rich", "Captain",
            ],
            "TATA": [
                "Nexon", "Harrier", "Tiago", "Altroz", "Safari",
                "Ace", "Ultra",
            ],
            "Mahindra": [
                "Scorpio", "XUV500", "Bolero", "KUV100", "Thar",
            ],
        }

        make_count = 0
        model_count = 0
        for make_name, models_list in MAKES_AND_MODELS.items():
            make, created = CarMake.objects.get_or_create(name=make_name)
            if created:
                make_count += 1
            for model_name in models_list:
                _, m_created = VehicleModel.objects.get_or_create(
                    make=make, name=model_name,
                )
                if m_created:
                    model_count += 1

        self.stdout.write(f"  🚗 Car Makes: {make_count} created ({CarMake.objects.count()} total)")
        self.stdout.write(f"  🚙 Vehicle Models: {model_count} created ({VehicleModel.objects.count()} total)")

    # ──────────────────────────────────────────────────────────────
    # SERVICE CATEGORIES
    # ──────────────────────────────────────────────────────────────

    def _seed_service_categories(self, flush):
        from apps.services.models import ServiceCategory

        if flush:
            ServiceCategory.objects.all().delete()

        CATEGORIES = [
            ("Towing Service", "Emergency towing and vehicle recovery service for breakdowns or accidents."),
            ("Tire Change", "Flat tire repair, tire replacement, and roadside tire services."),
            ("Battery Jump Start", "Dead battery jump-starting and battery replacement services."),
            ("General Repair", "General mechanical repair and maintenance services."),
            ("Engine Diagnostics", "Computer diagnostics and engine troubleshooting for check engine lights and performance issues."),
            ("Oil Change", "Engine oil and filter replacement service."),
            ("Brake Repair", "Brake pad replacement, brake fluid change, and brake system repair."),
            ("Electrical Repair", "Electrical system diagnostics and repair including wiring, alternator, and starter motor."),
            ("AC Repair", "Air conditioning and heating system diagnostics, recharge, and repair."),
            ("Transmission Repair", "Manual and automatic transmission repair and service."),
            ("Suspension & Steering", "Shock absorber, strut, and steering component repair and alignment."),
            ("Radiator Service", "Radiator repair, coolant flush, and cooling system service."),
            ("Exhaust System", "Muffler, catalytic converter, and exhaust pipe repair."),
            ("Fuel System", "Fuel pump, fuel injector, and fuel line repair services."),
            ("Body Work & Paint", "Dent repair, scratch removal, and vehicle painting services."),
            ("Windshield Repair", "Windshield chip repair and glass replacement."),
            ("Car Wash & Detailing", "Professional car washing, interior cleaning, and detailing services."),
            ("Key & Lock Service", "Car key replacement, lock repair, and lockout assistance."),
            ("Wheel Alignment", "Four-wheel alignment and balancing service."),
            ("Clutch Repair", "Clutch plate replacement and clutch system repair."),
            ("Head Gasket Repair", "Head gasket replacement and engine overhaul services."),
            ("Turbo Repair", "Turbocharger diagnostics, repair, and replacement."),
            ("Timing Belt/Chain", "Timing belt or timing chain replacement service."),
            ("Fuel Delivery", "Emergency fuel delivery for vehicles that have run out of fuel."),
            ("Vehicle Inspection", "Pre-purchase inspection, roadworthiness check, and annual inspection."),
            ("Hybrid/EV Service", "Specialized service for hybrid and electric vehicles including battery diagnostics."),
        ]

        count = 0
        for name, description in CATEGORIES:
            _, created = ServiceCategory.objects.get_or_create(
                name=name,
                defaults={"description": description, "is_active": True},
            )
            if created:
                count += 1

        self.stdout.write(f"  🔧 Service Categories: {count} created ({ServiceCategory.objects.count()} total)")

    # ──────────────────────────────────────────────────────────────
    # SPARE PART CATEGORIES
    # ──────────────────────────────────────────────────────────────

    def _seed_spare_part_categories(self, flush):
        from apps.inventory.models import SparePartCategory

        if flush:
            SparePartCategory.objects.all().delete()

        CATEGORIES = [
            ("Engine Parts", "Engine block components, gaskets, pistons, valves, and related parts."),
            ("Brake System", "Brake pads, rotors, calipers, brake fluid, and brake lines."),
            ("Tires & Wheels", "Tires, rims, wheel bearings, lug nuts, and wheel accessories."),
            ("Battery & Electrical", "Batteries, alternators, starters, fuses, wiring harnesses, and spark plugs."),
            ("Filters", "Oil filters, air filters, fuel filters, cabin filters, and transmission filters."),
            ("Belts & Hoses", "Serpentine belts, timing belts, radiator hoses, and heater hoses."),
            ("Suspension", "Shock absorbers, struts, springs, control arms, and bushings."),
            ("Exhaust", "Mufflers, catalytic converters, exhaust pipes, and exhaust manifolds."),
            ("Cooling System", "Radiators, water pumps, thermostats, coolant, and cooling fans."),
            ("Transmission", "Clutch kits, transmission fluid, gear sets, and CV joints."),
            ("Body Parts", "Bumpers, fenders, mirrors, door handles, and trim pieces."),
            ("Lights & Bulbs", "Headlights, tail lights, fog lights, turn signals, and interior bulbs."),
            ("Fluids & Lubricants", "Engine oil, transmission fluid, brake fluid, coolant, and grease."),
            ("Steering", "Power steering pumps, tie rods, steering racks, and steering fluid."),
            ("Fuel System", "Fuel pumps, fuel injectors, fuel lines, and fuel tanks."),
            ("AC & Heating", "Compressors, condensers, evaporators, refrigerant, and blower motors."),
            ("Ignition", "Spark plugs, ignition coils, distributors, and glow plugs."),
            ("Wipers & Glass", "Wiper blades, wiper motors, windshield washer fluid, and glass seals."),
            ("Interior Accessories", "Floor mats, seat covers, sun visors, and dashboard components."),
            ("Tools & Equipment", "Jacks, wrenches, diagnostic tools, and shop supplies."),
        ]

        count = 0
        for name, description in CATEGORIES:
            _, created = SparePartCategory.objects.get_or_create(
                name=name,
                defaults={"description": description},
            )
            if created:
                count += 1

        self.stdout.write(f"  🔩 Spare Part Categories: {count} created ({SparePartCategory.objects.count()} total)")

    # ──────────────────────────────────────────────────────────────
    # SUBSCRIPTION PLANS
    # ──────────────────────────────────────────────────────────────

    def _seed_subscription_plans(self, flush):
        from apps.subscriptions.models import SubscriptionPlan

        if flush:
            SubscriptionPlan.objects.all().delete()

        PLANS = [
            {
                "name": "Free Trial",
                "price": 0,
                "duration_days": 14,
                "description": "14-day free trial with basic features. Perfect for trying out the platform.",
                "features": [
                    "receive_requests",
                    "basic_dashboard",
                    "limited_technicians",
                ],
                "is_active": True,
            },
            {
                "name": "Starter Monthly",
                "price": 500,
                "duration_days": 30,
                "description": "Monthly plan for small garages. Includes core features to manage your business.",
                "features": [
                    "receive_requests",
                    "basic_dashboard",
                    "up_to_3_technicians",
                    "inventory_management",
                    "revenue_tracking",
                    "customer_messaging",
                ],
                "is_active": True,
            },
            {
                "name": "Professional Monthly",
                "price": 1200,
                "duration_days": 30,
                "description": "Monthly plan for established garages. Full access to all features and priority listing.",
                "features": [
                    "receive_requests",
                    "full_dashboard",
                    "unlimited_technicians",
                    "inventory_management",
                    "revenue_tracking",
                    "csv_export",
                    "customer_messaging",
                    "priority_listing",
                    "analytics",
                ],
                "is_active": True,
            },
            {
                "name": "Professional Quarterly",
                "price": 3000,
                "duration_days": 90,
                "description": "Quarterly plan with 17% savings. All professional features for 3 months.",
                "features": [
                    "receive_requests",
                    "full_dashboard",
                    "unlimited_technicians",
                    "inventory_management",
                    "revenue_tracking",
                    "csv_export",
                    "customer_messaging",
                    "priority_listing",
                    "analytics",
                ],
                "is_active": True,
            },
            {
                "name": "Enterprise Annual",
                "price": 10000,
                "duration_days": 365,
                "description": "Annual enterprise plan with 30% savings. Best value for serious businesses.",
                "features": [
                    "receive_requests",
                    "full_dashboard",
                    "unlimited_technicians",
                    "inventory_management",
                    "revenue_tracking",
                    "csv_export",
                    "customer_messaging",
                    "priority_listing",
                    "analytics",
                    "api_access",
                    "dedicated_support",
                    "custom_branding",
                ],
                "is_active": True,
            },
        ]

        count = 0
        for plan_data in PLANS:
            _, created = SubscriptionPlan.objects.get_or_create(
                name=plan_data["name"],
                defaults=plan_data,
            )
            if created:
                count += 1

        self.stdout.write(f"  💳 Subscription Plans: {count} created ({SubscriptionPlan.objects.count()} total)")
