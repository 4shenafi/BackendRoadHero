"""
Meta & Reference Data URL routes.
Public endpoints for populating dropdowns dynamically.
"""

from django.urls import path
from . import views

app_name = "meta"

urlpatterns = [
    path("vehicle-makes", views.VehicleMakeListView.as_view(), name="vehicle-makes"),
    path(
        "vehicle-makes/<int:make_id>/models",
        views.VehicleModelListView.as_view(),
        name="vehicle-models",
    ),
    path("service-types", views.ServiceTypeListView.as_view(), name="service-types"),
]
