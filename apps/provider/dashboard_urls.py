from django.urls import path
from apps.provider import views
app_name = "provider_dashboard"
urlpatterns = [
    path("metrics", views.DashboardMetricsView.as_view(), name="metrics"),
]
