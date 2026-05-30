"""
Provider availability / scheduling URLs.
Mounted under /api/v1/provider/availability/
"""

from django.urls import path

from apps.provider.views import (
    AvailabilityListCreateView,
    AvailabilityDeleteView,
    UnavailabilityListCreateView,
    UnavailabilityDeleteView,
)

urlpatterns = [
    path("", AvailabilityListCreateView.as_view(), name="availability-list-create"),
    path("<int:pk>/", AvailabilityDeleteView.as_view(), name="availability-delete"),
    path("unavailable/", UnavailabilityListCreateView.as_view(), name="unavailability-list-create"),
    path("unavailable/<int:pk>/", UnavailabilityDeleteView.as_view(), name="unavailability-delete"),
]
