from django.urls import path
from apps.inventory import views

app_name = "inventory"

urlpatterns = [
    path("categories/", views.SparePartCategoryListView.as_view(), name="categories"),
    path("parts/", views.SparePartListCreateView.as_view(), name="part-list-create"),
    path("parts/<int:pk>/", views.SparePartDetailView.as_view(), name="part-detail"),
]
