from django.urls import path
from apps.provider import views
app_name = "provider_technicians"
urlpatterns = [
    path("", views.TechnicianListCreateView.as_view(), name="technician-list-create"),
    path("<int:pk>", views.TechnicianDetailView.as_view(), name="technician-detail"),
]
