from django.urls import path, include
from apps.driver import views

app_name = "driver_requests"

urlpatterns = [
    path("", views.RequestListCreateView.as_view(), name="request-list-create"),
    path("<int:pk>", views.RequestDetailView.as_view(), name="request-detail"),
    path("<int:pk>/tracking", views.RequestTrackingView.as_view(), name="request-tracking"),
    path("<int:pk>/cancel", views.RequestCancelView.as_view(), name="request-cancel"),
    path("<int:pk>/reschedule", views.RequestRescheduleView.as_view(), name="request-reschedule"),
    path("<int:pk>/rebook", views.RequestRebookView.as_view(), name="request-rebook"),
    path("<int:pk>/reviews", views.RequestReviewView.as_view(), name="request-review"),
    path("<int:pk>/pay/", include("apps.driver.payment_urls")),
]
