from django.urls import path
from apps.provider import views
app_name = "provider_services"
urlpatterns = [
    path("categories", views.ServiceCategoryListView.as_view(), name="category-list"),
    path("", views.ServiceListCreateView.as_view(), name="service-list-create"),
    path("<int:pk>", views.ServiceUpdateView.as_view(), name="service-update"),
]
