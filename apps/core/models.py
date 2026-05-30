"""
Base models shared across all apps.

Includes:
- TimeStampedModel: Abstract base with created/updated timestamps
- IdempotencyKey: Duplicate operation prevention
- CommissionRule: Configurable commission rates
- AuditLog: Immutable audit trail for sensitive operations
"""

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model with created/updated timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class IdempotencyKey(models.Model):
    """
    Stores client-generated idempotency keys to prevent duplicate operations.
    Used for critical POST endpoints (request creation, payment, etc.).
    """

    key = models.UUIDField(unique=True, db_index=True)
    response_data = models.JSONField(null=True, blank=True)
    status_code = models.IntegerField(default=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Idempotency Key"
        verbose_name_plural = "Idempotency Keys"

    def __str__(self):
        return str(self.key)


class CommissionRule(TimeStampedModel):
    """
    Configurable commission rules for the platform.
    Supports percentage-based and fixed-fee commissions per payment method.
    """

    class JobType(models.TextChoices):
        ANY = "ANY", "Any"
        EMERGENCY = "EMERGENCY", "Emergency"
        SCHEDULED = "SCHEDULED", "Scheduled"

    payment_method = models.CharField(
        max_length=20, blank=True, default="",
        help_text="Payment method this rule applies to (empty = all).",
    )
    job_type = models.CharField(
        max_length=20,
        choices=JobType.choices,
        default=JobType.ANY,
    )
    min_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
    )
    max_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Null = no upper limit.",
    )
    commission_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Percentage commission (e.g., 7.00 = 7%).",
    )
    fixed_commission = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Fixed fee in ETB (e.g., 20.00 for cash jobs).",
    )
    effective_from = models.DateTimeField()
    effective_to = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Commission Rule"
        verbose_name_plural = "Commission Rules"
        ordering = ["-effective_from"]

    def __str__(self):
        return (
            f"Commission: {self.commission_percent}% + {self.fixed_commission} ETB "
            f"({self.payment_method or 'all methods'})"
        )

    def calculate(self, amount):
        """Calculate commission for a given amount."""
        pct = (amount * self.commission_percent / 100)
        return pct + self.fixed_commission


class AuditLog(models.Model):
    """
    Immutable audit trail for sensitive platform operations.
    Records who did what, when, and what changed.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_logs",
    )
    action = models.CharField(
        max_length=100,
        help_text="e.g., 'provider.verified', 'payment.refunded', 'quote.approved'",
    )
    resource_type = models.CharField(
        max_length=100,
        help_text="Model name: 'ServiceRequest', 'ProviderProfile', etc.",
    )
    resource_id = models.PositiveIntegerField()
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["resource_type", "resource_id"]),
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["action"]),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.actor}: {self.action} on {self.resource_type}#{self.resource_id}"
