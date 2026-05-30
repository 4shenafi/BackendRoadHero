from django.urls import path
from apps.provider import views
app_name = "provider_notifications"
urlpatterns = [
    path("", views.ProviderNotificationListView.as_view(), name="notification-list"),
    path("<int:pk>/read", views.ProviderMarkNotificationReadView.as_view(), name="notification-read"),
    path("read-all", views.ProviderMarkAllNotificationsReadView.as_view(), name="notifications-read-all"),
]
