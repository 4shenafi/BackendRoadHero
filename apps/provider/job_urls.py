from django.urls import path
from apps.provider import views
app_name = "provider_jobs"
urlpatterns = [
    path("", views.JobListView.as_view(), name="job-list"),
    path("<int:pk>/accept", views.JobAcceptView.as_view(), name="job-accept"),
    path("<int:pk>/reject", views.JobRejectView.as_view(), name="job-reject"),
    path("<int:pk>/status", views.JobStatusUpdateView.as_view(), name="job-status"),
    path("<int:pk>/finalize", views.JobFinalizeView.as_view(), name="job-finalize"),
    path("<int:pk>/messages", views.JobMessageListCreateView.as_view(), name="job-messages"),
    # V2: Quote creation on a job
    path("<int:pk>/quotes", views.QuoteCreateView.as_view(), name="job-quote-create"),
]
