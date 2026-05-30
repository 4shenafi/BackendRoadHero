"""
Driver App URL router.
All driver-facing endpoints mounted under /api/v1/driver/.
"""

from django.urls import path, include

app_name = "driver"

urlpatterns = [
    # Meta & Reference Data (public)
    path("meta/", include("apps.driver.meta.urls")),
    # Authentication & Onboarding
    path("auth/", include("apps.driver.auth_urls")),
    # Profile, Settings & Payments
    path("users/", include("apps.driver.user_urls")),
    # Vehicle Management
    path("vehicles/", include("apps.driver.vehicle_urls")),
    # Provider Discovery
    path("providers/", include("apps.driver.provider_urls")),
    # Requests & Appointments (unified)
    path("requests/", include("apps.driver.request_urls")),
    # Favorites
    path("favorites/", include("apps.driver.favorite_urls")),
    # Notifications
    path("notifications/", include("apps.driver.notification_urls")),
    # Utilities (uploads)
    path("utils/", include("apps.driver.util_urls")),
    # Support & Disputes
    path("support/", include("apps.driver.support_urls")),
]
