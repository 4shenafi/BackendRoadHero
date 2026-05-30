"""
Provider discovery URL routes.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_providers"

urlpatterns = [
    path("nearby", views.NearbyProvidersView.as_view(), name="nearby"),
    path("<int:pk>", views.ProviderDetailView.as_view(), name="provider-detail"),
    path("<int:pk>/spare-parts", views.ProviderSparePartsView.as_view(), name="provider-spare-parts"),
]
