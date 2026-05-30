"""
Favorites URL routes.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_favorites"

urlpatterns = [
    path("", views.FavoriteListCreateView.as_view(), name="favorite-list-create"),
    path("<int:provider_id>", views.FavoriteDeleteView.as_view(), name="favorite-delete"),
]
