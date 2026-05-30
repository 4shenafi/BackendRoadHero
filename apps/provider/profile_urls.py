from django.urls import path
from apps.provider import views
app_name = "provider_profile"
urlpatterns = [
    path("settings", views.ProfileSettingsView.as_view(), name="settings"),
    path("availability", views.ProfileAvailabilityView.as_view(), name="availability"),
    path("notification-preferences", views.NotificationPreferencesView.as_view(), name="notification-preferences"),
    path("change-password", views.ProviderChangePasswordView.as_view(), name="change-password"),
]

