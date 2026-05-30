"""
RoadHero URL Configuration.
"""

import os
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as static_serve
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

from django.http import JsonResponse

API_DOC_ROOT = os.path.join(settings.BASE_DIR, "api-doc")

from apps.core.admin_dashboard import admin_dashboard


def health_check(request):
    """Health check endpoint for load balancer."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    # Health check (must be first for LB)
    path("health/", health_check, name="health-check"),
    # Custom admin dashboard (before admin.site.urls so it overrides the index)
    path("admin/", admin_dashboard, name="admin-dashboard"),
    path("admin/", admin.site.urls),
    # ── Driver App API v1 (new spec) ──
    path("api/v1/driver/", include("apps.driver.urls")),
    # ── Provider Web App API v1 (new spec) ──
    path("api/v1/provider/", include("apps.provider.urls")),
    # ── Legacy / Provider / Admin endpoints (backward compatibility) ──
    path("api/v1/auth/", include("apps.users.urls.auth_urls")),
    path("api/v1/users/", include("apps.users.urls.user_urls")),
    path("api/v1/services/", include("apps.services.urls")),
    path("api/v1/inventory/", include("apps.inventory.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/subscriptions/", include("apps.subscriptions.urls")),
    path("api/v1/analytics/", include("apps.analytics.urls")),
    # ── Webhooks (Chapa, etc.) ──
    path("api/v1/webhooks/", include("config.webhook_urls")),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
    # ── Custom API Documentation (static HTML) ──
    path("api-doc/", lambda r: static_serve(r, "index.html", document_root=API_DOC_ROOT)),
    re_path(r"^api-doc/(?P<path>.*)$", static_serve, {"document_root": API_DOC_ROOT}),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

    # Debug toolbar
    try:
        import debug_toolbar

        urlpatterns += [path("__debug__/", include(debug_toolbar.urls))]
    except ImportError:
        pass
