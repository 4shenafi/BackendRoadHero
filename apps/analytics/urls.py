from django.urls import path
from apps.analytics import views

app_name = "analytics"

urlpatterns = [
    # Admin endpoints
    path("admin/providers/pending/", views.PendingProvidersView.as_view(), name="pending-providers"),
    path("admin/providers/<int:pk>/verify/", views.VerifyProviderView.as_view(), name="verify-provider"),
    path("admin/requests/", views.AdminRequestMonitorView.as_view(), name="admin-requests"),
    path("admin/reports/", views.GenerateReportView.as_view(), name="admin-reports"),
    path("admin/announcements/", views.BroadcastAnnouncementView.as_view(), name="broadcast"),
    path("admin/dashboard/", views.AdminDashboardView.as_view(), name="admin-dashboard"),
    # Provider analytics
    path("provider/", views.ProviderAnalyticsView.as_view(), name="provider-analytics"),
]
