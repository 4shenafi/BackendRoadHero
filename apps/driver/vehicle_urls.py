"""
Vehicle management URL routes.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_vehicles"

urlpatterns = [
    path("", views.VehicleListCreateView.as_view(), name="vehicle-list-create"),
    path("<int:pk>", views.VehicleDetailView.as_view(), name="vehicle-detail"),
]
