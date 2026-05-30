from django.urls import path
from apps.provider import views
app_name = "provider_tech"
urlpatterns = [
    path("profile", views.TechProfileView.as_view(), name="tech-profile"),
    path("jobs", views.TechJobListView.as_view(), name="tech-jobs"),
    path("jobs/history", views.TechJobHistoryView.as_view(), name="tech-job-history"),
    path("jobs/<int:pk>/status", views.TechJobStatusUpdateView.as_view(), name="tech-job-status"),
]
