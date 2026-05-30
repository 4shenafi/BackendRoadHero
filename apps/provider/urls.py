"""
Provider Web App URL router.
All provider-facing endpoints mounted under /api/v1/provider/.
"""

from django.urls import path, include

app_name = "provider"

urlpatterns = [
    # Auth & Onboarding
    path("auth/", include("apps.provider.auth_urls")),
    path("onboarding/", include("apps.provider.onboarding_urls")),
    # Dashboard
    path("dashboard/", include("apps.provider.dashboard_urls")),
    # Profile & Settings
    path("profile/", include("apps.provider.profile_urls")),
    # Service Catalog
    path("services/", include("apps.provider.service_urls")),
    # Technician Management
    path("technicians/", include("apps.provider.technician_urls")),
    # Inventory
    path("inventory/", include("apps.provider.inventory_urls")),
    # Jobs (Request Queue)
    path("jobs/", include("apps.provider.job_urls")),
    # Revenue Journal
    path("revenue/", include("apps.provider.revenue_urls")),
    # Subscriptions
    path("subscriptions/", include("apps.provider.subscription_urls")),
    # Reviews
    path("reviews/", include("apps.provider.review_urls")),
    # Notifications
    path("notifications/", include("apps.provider.notification_urls")),
    # Utilities
    path("utils/", include("apps.provider.util_urls")),
    # Support & Disputes
    path("support/", include("apps.provider.support_urls")),
    # ── V2 Endpoints ──
    # Quote Engine
    path("quotes/", include("apps.provider.quote_urls")),
    # Technician App
    path("tech/", include("apps.provider.tech_urls")),
    # Analytics
    path("analytics/", include("apps.provider.analytics_urls")),
    # Availability / Scheduling
    path("availability/", include("apps.provider.availability_urls")),
]
