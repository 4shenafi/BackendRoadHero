"""
Production settings — extends base.
"""

import os

from .base import *  # noqa: F401, F403

DEBUG = False

# ---------- Security ----------
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# SSL is terminated at nginx, so Django should NOT redirect
SECURE_SSL_REDIRECT = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Cookie security — disabled for now (API-only, JWT auth, no browser sessions)
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# HSTS — handled by nginx, disabled in Django to avoid double-header issues
SECURE_HSTS_SECONDS = 0

# ---------- Hosts (temporary: allow all) ----------
ALLOWED_HOSTS = ["*"]

# ---------- CORS (temporary: allow all) ----------
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
]
CORS_ALLOW_METHODS = [
    "DELETE",
    "GET",
    "OPTIONS",
    "PATCH",
    "POST",
    "PUT",
]

# ---------- CSRF (temporary: allow all) ----------
CSRF_TRUSTED_ORIGINS = [
    "https://*",
    "http://*",
]

# Prevent Django from redirecting POST requests with 301
APPEND_SLASH = False

# ---------- Database ----------
DATABASES["default"]["CONN_MAX_AGE"] = 600  # noqa: F405

# ---------- Logging ----------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "WARNING",
        },
        "apps": {
            "handlers": ["console"],
            "level": "INFO",
        },
    },
}

# ---------- Static & Media Files ----------
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")  # noqa: F405
MEDIA_ROOT = os.path.join(BASE_DIR, "media")  # noqa: F405

# ---------- AWS S3 Storage Config ----------
AWS_ACCESS_KEY_ID = config("AWS_ACCESS_KEY_ID", default="")  # noqa: F405
AWS_SECRET_ACCESS_KEY = config("AWS_SECRET_ACCESS_KEY", default="")  # noqa: F405
AWS_STORAGE_BUCKET_NAME = config("AWS_STORAGE_BUCKET_NAME", default="roadhero-uploads")  # noqa: F405
AWS_S3_REGION_NAME = config("AWS_S3_REGION", default="eu-west-1")  # noqa: F405

AWS_DEFAULT_ACL = "public-read"
AWS_S3_OBJECT_PARAMETERS = {
    "CacheControl": "max-age=86400",
}
AWS_QUERYSTRING_AUTH = False  # Public URLs, no query string signing

AWS_S3_CUSTOM_DOMAIN = f"{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com"
MEDIA_URL = f"https://{AWS_S3_CUSTOM_DOMAIN}/"

# Django 5.x STORAGES configuration
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

# Add storages to INSTALLED_APPS
INSTALLED_APPS += ["storages"]  # noqa: F405

# ---------- Whitenoise ----------
# Insert whitenoise after SecurityMiddleware
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
WHITENOISE_MANIFEST_STRICT = False
