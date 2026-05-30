"""
Notification URL routes.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_notifications"

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="notification-list"),
    path("<int:pk>/read", views.MarkNotificationReadView.as_view(), name="notification-read"),
    path("read-all", views.MarkAllNotificationsReadView.as_view(), name="notifications-read-all"),
]
