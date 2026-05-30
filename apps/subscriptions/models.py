"""
Subscription and payment models for provider subscriptions via Chapa.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class SubscriptionPlan(models.Model):
    """Available subscription plans for providers."""

    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price in ETB.")
    duration_days = models.PositiveIntegerField(help_text="Duration in days.")
    description = models.TextField(blank=True, default="")
    features = models.JSONField(
        default=list, blank=True,
        help_text='e.g. ["priority_listing", "analytics", "reminders"]',
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Subscription Plan"
        verbose_name_plural = "Subscription Plans"
        ordering = ["price"]

    def __str__(self):
        return f"{self.name} — {self.price} ETB / {self.duration_days} days"


class PaymentRecord(TimeStampedModel):
    """Records of subscription payments processed via Chapa."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    class PaymentType(models.TextChoices):
        GATEWAY = "GATEWAY", "Chapa/Telebirr Gateway"
        MANUAL_PROOF = "MANUAL_PROOF", "Manual Bank/Telebirr Transfer"

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payment_records",
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.SET_NULL,
        null=True,
        related_name="payments",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="ETB")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING,
    )

    # Chapa transaction details
    chapa_tx_ref = models.CharField(
        max_length=255, unique=True,
        help_text="Chapa transaction reference.",
    )
    chapa_checkout_url = models.URLField(blank=True, default="")
    chapa_response = models.JSONField(null=True, blank=True)

    # Manual proof of payment
    payment_type = models.CharField(
        max_length=20,
        choices=PaymentType.choices,
        default=PaymentType.GATEWAY,
    )
    transaction_reference = models.CharField(
        max_length=255, blank=True, default="",
        help_text="Manual bank/Telebirr transaction reference.",
    )
    receipt_url = models.URLField(
        blank=True, default="",
        help_text="URL to uploaded receipt image/PDF.",
    )

    # Subscription period
    subscription_start = models.DateTimeField(null=True, blank=True)
    subscription_end = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Payment Record"
        verbose_name_plural = "Payment Records"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Payment #{self.pk}: {self.provider} — {self.amount} {self.currency} ({self.status})"
