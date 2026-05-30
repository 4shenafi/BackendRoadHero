from django.urls import path
from apps.provider import views
app_name = "provider_subscriptions"
urlpatterns = [
    path("status", views.SubscriptionStatusView.as_view(), name="status"),
    path("submit-proof", views.SubscriptionSubmitProofView.as_view(), name="submit-proof"),
    path("pay", views.SubscriptionPayView.as_view(), name="pay"),
]
