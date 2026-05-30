"""
User profile, settings, and payment method URL routes.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_users"

urlpatterns = [
    path("me", views.DriverProfileView.as_view(), name="profile"),
    path("me/settings", views.DriverSettingsView.as_view(), name="settings"),
]
