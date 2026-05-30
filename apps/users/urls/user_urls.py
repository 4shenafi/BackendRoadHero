"""
User profile URL routes.
"""

from django.urls import path
from apps.users import views

app_name = "users"

urlpatterns = [
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("car-makes/", views.CarMakeListView.as_view(), name="car-makes"),
    path(
        "providers/<int:pk>/",
        views.ProviderDetailView.as_view(),
        name="provider-detail",
    ),
    path(
        "providers/<int:pk>/prices/",
        views.ProviderPricesView.as_view(),
        name="provider-prices",
    ),
]
