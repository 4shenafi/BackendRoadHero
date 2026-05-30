"""
Driver payment URL routes.
"""
from django.urls import path
from apps.driver import views

app_name = "driver_payments"

urlpatterns = [
    path("chapa", views.InitiateChapaPaymentView.as_view(), name="pay-chapa"),
    path("manual", views.ConfirmManualPaymentView.as_view(), name="pay-manual"),
]
