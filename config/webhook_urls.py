"""
Webhook URL routes for external services (Chapa payments, etc.).
"""
from django.urls import path
from apps.driver.views import ChapaWebhookView

app_name = "webhooks"

urlpatterns = [
    path("chapa", ChapaWebhookView.as_view(), name="chapa-webhook"),
]
