"""
Support & dispute thread URL routes for driver side.
"""
from django.urls import path
from apps.driver import views

app_name = "driver_support"

urlpatterns = [
    path("threads", views.DriverSupportThreadListCreateView.as_view(), name="thread-list-create"),
    path("threads/<int:thread_id>/messages", views.DriverSupportMessageListCreateView.as_view(), name="thread-messages"),
]
