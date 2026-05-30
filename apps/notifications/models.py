"""
Notification model for in-app notifications.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Notification(TimeStampedModel):
    """In-app notifications for all user types."""

    class Type(models.TextChoices):
        REQUEST = "REQUEST", "Service Request"
        APPOINTMENT = "APPOINTMENT", "Appointment"
        SYSTEM = "SYSTEM", "System Announcement"
        REMINDER = "REMINDER", "Inspection Reminder"
        VERIFICATION = "VERIFICATION", "Verification Update"
        SUBSCRIPTION = "SUBSCRIPTION", "Subscription"
        REVIEW = "REVIEW", "Review"
        CHAT = "CHAT", "New Message"
        QUOTE = "QUOTE", "Quote Update"
        PAYMENT = "PAYMENT", "Payment Update"
        DISPUTE = "DISPUTE", "Dispute"
        JOB_UPDATE = "JOB_UPDATE", "Job Status Update"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.SYSTEM, db_index=True,
    )
    is_read = models.BooleanField(default=False, db_index=True)

    # Optional link to related object
    related_object_id = models.PositiveIntegerField(null=True, blank=True)
    related_object_type = models.CharField(max_length=50, blank=True, default="")

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"]),
        ]

    def __str__(self):
        status = "✓" if self.is_read else "●"
        return f"{status} {self.title} → {self.user}"
