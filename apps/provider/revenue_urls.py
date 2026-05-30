from django.urls import path
from apps.provider import views
app_name = "provider_revenue"
urlpatterns = [
    path("transactions", views.RevenueTransactionListView.as_view(), name="transactions"),
    path("walk-in", views.RevenueWalkInView.as_view(), name="walk-in"),
    path("export", views.RevenueExportView.as_view(), name="export"),
]
