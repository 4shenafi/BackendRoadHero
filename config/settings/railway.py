"""
Railway.com Production Settings
Extends prod.py — handles DATABASE_URL & REDIS_URL from Railway env vars.
"""

import os
import dj_database_url
from .prod import *  # noqa: F401, F403

# ── Database (Railway provides DATABASE_URL) ────────────────────────────────
DATABASE_URL = os.environ.get("DATABASE_URL", "")

if DATABASE_URL:
    db_config = dj_database_url.config(
        default=DATABASE_URL,
        conn_max_age=600,
        ssl_require=True,
    )
    # Force PostGIS engine for GIS support
    db_config["ENGINE"] = "django.contrib.gis.db.backends.postgis"
    DATABASES = {"default": db_config}  # noqa: F405

# ── Redis (Railway provides REDIS_URL or REDIS_PRIVATE_URL) ─────────────────
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

CHANNEL_LAYERS = {  # noqa: F405
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [REDIS_URL],
        },
    },
}

CELERY_BROKER_URL = REDIS_URL  # noqa: F405
CELERY_RESULT_BACKEND = REDIS_URL  # noqa: F405

# ── Railway PORT ─────────────────────────────────────────────────────────────
PORT = os.environ.get("PORT", "8000")
