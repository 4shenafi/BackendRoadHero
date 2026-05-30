"""
Django base settings for RoadHero project.
"""

import os
from pathlib import Path
from datetime import timedelta
from decouple import config, Csv

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Security
SECRET_KEY = config("DJANGO_SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = config("DJANGO_DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

# Application definition
DJANGO_APPS = [
    "jazzmin",
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "channels",
    "django_celery_beat",
    "drf_spectacular",
    "import_export",
]

LOCAL_APPS = [
    "apps.core",
    "apps.users",
    "apps.services",
    "apps.dispatch",
    "apps.driver",
    "apps.inventory",
    "apps.notifications",
    "apps.subscriptions",
    "apps.analytics",
    "apps.provider",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.RequestLoggingMiddleware",
    "apps.core.middleware.InputSanitizationMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database — PostgreSQL + PostGIS
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": config("DB_NAME", default="roadhero"),
        "USER": config("DB_USER", default="roadhero"),
        "PASSWORD": config("DB_PASSWORD", default="roadhero_password"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
    }
}

# Custom user model
AUTH_USER_MODEL = "users.User"

# Authentication backends
AUTHENTICATION_BACKENDS = [
    "apps.users.backends.PhoneNumberBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Addis_Ababa"
USE_I18N = True
USE_TZ = True

# Static & Media files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Default primary key
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------- Django REST Framework ----------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": (
        "apps.core.renderers.StandardJSONRenderer",
    ),
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.custom_exception_handler",
}

# ---------- SimpleJWT ----------
# SECURITY: 15-minute access tokens with 30-day refresh tokens
# Clients must use refresh token flow (already implemented)
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=config("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", default=15, cast=int)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=config("JWT_REFRESH_TOKEN_LIFETIME_DAYS", default=30, cast=int)
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---------- Django Channels ----------
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [config("REDIS_URL", default="redis://localhost:6379/0")],
        },
    },
}

# ---------- Celery ----------
CELERY_BROKER_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# Celery Beat periodic tasks
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    # ── Driver ────────────────────────────────────────────
    "vehicle-inspection-reminder": {
        "task": "driver.vehicle_inspection_reminder",
        "schedule": crontab(hour=8, minute=0),  # Daily at 08:00 EAT
    },
    "auto-cancel-stale-requests": {
        "task": "driver.auto_cancel_stale_requests",
        "schedule": crontab(minute="*/5"),  # Every 5 minutes
    },
    # ── Subscriptions ─────────────────────────────────────
    "subscription-expiry-warning": {
        "task": "subscriptions.subscription_expiry_warning",
        "schedule": crontab(hour=9, minute=0),  # Daily at 09:00 EAT
    },
    "deactivate-expired-subscriptions": {
        "task": "subscriptions.deactivate_expired_subscriptions",
        "schedule": crontab(hour=0, minute=30),  # Daily at 00:30 EAT
    },
    # ── Jobs / Broadcasts ─────────────────────────────────
    "expire-unanswered-broadcasts": {
        "task": "jobs.expire_unanswered_broadcasts",
        "schedule": crontab(minute="*/5"),  # Every 5 minutes
    },
    "send-appointment-reminders": {
        "task": "jobs.send_appointment_reminders",
        "schedule": crontab(minute=0),  # Every hour, on the hour
    },
    # ── Quotes / Payments ─────────────────────────────────
    "expire-pending-quotes": {
        "task": "payments.expire_pending_quotes",
        "schedule": crontab(minute="*/5"),  # Every 5 minutes
    },
    "reconcile-pending-payments": {
        "task": "payments.reconcile_pending_payments",
        "schedule": crontab(minute="*/30"),  # Every 30 minutes
    },
    "generate-weekly-provider-reports": {
        "task": "payments.generate_weekly_provider_reports",
        "schedule": crontab(hour=0, minute=0, day_of_week="sunday"),
    },
    # ── Inventory ─────────────────────────────────────────
    "release-expired-reservations": {
        "task": "payments.release_expired_reservations",
        "schedule": crontab(minute="*/10"),  # Every 10 minutes
    },
}

# ---------- AWS S3 (File Uploads) ----------
AWS_ACCESS_KEY_ID = config("AWS_ACCESS_KEY_ID", default="")
AWS_SECRET_ACCESS_KEY = config("AWS_SECRET_ACCESS_KEY", default="")
AWS_STORAGE_BUCKET_NAME = config("AWS_STORAGE_BUCKET_NAME", default="roadhero-uploads")
AWS_S3_REGION_NAME = config("AWS_S3_REGION", default="eu-west-1")

# ---------- CORS ----------
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000",
    cast=Csv(),
)
CORS_ALLOW_CREDENTIALS = True

# ---------- DRF Spectacular (API docs) ----------
SPECTACULAR_SETTINGS = {
    "TITLE": "RoadHero API",
    "DESCRIPTION": "API for RoadHero: Driver Support Platform for Roadside Assistance in Ethiopia",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---------- RoadHero Custom Settings ----------
# Ethiopia bounding box for geofencing validation
ETHIOPIA_BOUNDS = {
    "MIN_LAT": 3.4,
    "MAX_LAT": 14.9,
    "MIN_LNG": 33.0,
    "MAX_LNG": 48.0,
}

# Dispatch settings
DISPATCH_INITIAL_RADIUS_KM = 5
DISPATCH_EXPANDED_RADIUS_KM = 10
DISPATCH_MAX_RADIUS_KM = 15
DISPATCH_TIMEOUT_SECONDS = 120  # 2 minutes before expanding

# AI settings
AI_API_KEY = config("AI_API_KEY", default="")
AI_API_PROVIDER = config("AI_API_PROVIDER", default="openai")

# Chapa payment
CHAPA_SECRET_KEY = config("CHAPA_SECRET_KEY", default="")
CHAPA_WEBHOOK_SECRET = config("CHAPA_WEBHOOK_SECRET", default="")
BASE_URL = config("BASE_URL", default="https://roadhero.online")

# SMS
SMS_GATEWAY_API_KEY = config("SMS_GATEWAY_API_KEY", default="")
SMS_GATEWAY_SENDER_ID = config("SMS_GATEWAY_SENDER_ID", default="RoadHero")

# ---------- Rate Limits ----------
# path_prefix → {calls: N, period: seconds}
RATE_LIMITS = {}

# ---------- Django Import/Export ----------
IMPORT_EXPORT_USE_TRANSACTIONS = True

# ---------- Jazzmin Admin Theme ----------
JAZZMIN_SETTINGS = {
    # Window / tab title
    "site_title": "RoadHero Admin",
    "site_header": "RoadHero",
    "site_brand": "RoadHero",
    "welcome_sign": "Welcome to RoadHero Admin Portal",
    "copyright": "RoadHero Ethiopia",

    # Top-left logo (set to None to hide)
    "site_logo": None,
    "login_logo": None,
    "site_logo_classes": "",
    "site_icon": None,

    # Search bar
    "search_model": ["users.User", "users.ProviderProfile"],

    # ----- Sidebar Model Icons (FontAwesome 5) -----
    "icons": {
        # Auth & Users
        "auth": "fas fa-shield-alt",
        "auth.Group": "fas fa-users-cog",
        "users.User": "fas fa-user",
        "users.CarMake": "fas fa-industry",
        "users.VehicleModel": "fas fa-car-side",
        "users.Vehicle": "fas fa-car",
        "users.DriverProfile": "fas fa-id-card",
        "users.ProviderProfile": "fas fa-store",
        "users.OTPCode": "fas fa-key",
        # Services
        "services.ServiceCategory": "fas fa-tools",
        "services.ServiceRequest": "fas fa-headset",
        "services.Appointment": "fas fa-calendar-check",
        "services.Review": "fas fa-star",
        "services.FavoriteProvider": "fas fa-heart",
        "services.CommonIssuePrice": "fas fa-tags",
        # Provider
        "provider.Technician": "fas fa-hard-hat",
        "provider.ProviderService": "fas fa-wrench",
        "provider.RevenueTransaction": "fas fa-coins",
        "provider.ChatMessage": "fas fa-comments",
        # Subscriptions
        "subscriptions.SubscriptionPlan": "fas fa-gem",
        "subscriptions.PaymentRecord": "fas fa-receipt",
        # Inventory
        "inventory.SparePartCategory": "fas fa-layer-group",
        "inventory.SparePart": "fas fa-cogs",
        # Notifications
        "notifications.Notification": "fas fa-bell",
        "notifications.BroadcastNotification": "fas fa-bullhorn",
        # Celery Beat
        "django_celery_beat.PeriodicTask": "fas fa-clock",
        "django_celery_beat.CrontabSchedule": "fas fa-stopwatch",
        # Admin log
        "admin.LogEntry": "fas fa-clipboard-list",
    },

    # ----- Top Menu Links -----
    "topmenu_links": [
        {"name": "Home", "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "API Docs", "url": "/api-doc/", "new_window": True},
        {"name": "Swagger", "url": "/api/schema/swagger-ui/", "new_window": True},
    ],

    # ----- Sidebar App Ordering & Custom Links -----
    "order_with_respect_to": [
        "users",
        "services",
        "provider",
        "subscriptions",
        "inventory",
        "notifications",
        "django_celery_beat",
        "auth",
    ],

    "custom_links": {
        "users": [{
            "name": "Pending Verifications",
            "url": "/admin/users/providerprofile/?verification_status__exact=PENDING",
            "icon": "fas fa-exclamation-triangle",
            "permissions": ["users.change_providerprofile"],
        }],
    },

    # ----- UI Behaviour -----
    "show_sidebar": True,
    "navigation_expanded": False,
    "hide_apps": ["token_blacklist"],
    "hide_models": [],
    "default_icon_parents": "fas fa-folder",
    "default_icon_children": "fas fa-circle",

    # Related modal
    "related_modal_active": True,

    # ----- Change-form layout -----
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {
        "users.User": "horizontal_tabs",
        "users.ProviderProfile": "horizontal_tabs",
        "services.ServiceRequest": "vertical_tabs",
    },
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": True,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "btn-primary",
    "accent": "accent-primary",
    "navbar": "navbar-white navbar-light",
    "no_navbar_border": False,
    "navbar_fixed": True,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,
    "sidebar": "sidebar-light-primary",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": True,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": False,
    "theme": "cosmo",
    "default_theme_mode": "light",
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-outline-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success",
    },
}

