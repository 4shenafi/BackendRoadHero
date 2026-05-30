from django.urls import path
from apps.provider import views
app_name = "provider_analytics"
urlpatterns = [
    path("revenue", views.AnalyticsRevenueBreakdownView.as_view(), name="revenue-breakdown"),
    path("top-parts", views.AnalyticsTopPartsView.as_view(), name="top-parts"),
    path("technicians", views.AnalyticsTechPerformanceView.as_view(), name="tech-performance"),
]
