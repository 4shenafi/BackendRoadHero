from django.urls import path
from apps.subscriptions import views

app_name = "subscriptions"

urlpatterns = [
    path("initiate/", views.InitiatePaymentView.as_view(), name="initiate-payment"),
    path("webhook/", views.ChapaWebhookView.as_view(), name="chapa-webhook"),
    path("status/", views.SubscriptionStatusView.as_view(), name="subscription-status"),
    path("history/", views.PaymentHistoryView.as_view(), name="payment-history"),
]
