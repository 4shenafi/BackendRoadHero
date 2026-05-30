"""
Service request models — the transactional heart of RoadHero.

Includes:
- ServiceCategory: Types of roadside services
- ServiceRequest: Unified state machine for emergency + scheduled requests
- Appointment: (DEPRECATED) Kept for migration compatibility
- Review: Driver feedback on providers
- FavoriteProvider: Bookmarked providers
- CommonIssuePrice: Provider standard pricing
"""

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel


class ServiceCategory(models.Model):
    """Types of roadside services offered on the platform."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")
    icon = models.ImageField(upload_to="service_categories/", null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Service Category"
        verbose_name_plural = "Service Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def icon_url(self):
        """Return full URL for the icon, or empty string."""
        if self.icon:
            return self.icon.url
        return ""


class ServiceRequest(TimeStampedModel):
    """
    Unified state machine for both emergency and scheduled assistance requests.

    New two-field state machine (v2):
      request_stage: BROADCAST → ASSIGNED → IN_PROGRESS → AWAITING_PAYMENT → COMPLETED | CANCELLED | DISPUTED
      job_status:    null → EN_ROUTE → ARRIVED → DIAGNOSING → REPAIRING → DONE

    Legacy single-field (status) retained for backward compatibility.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        EN_ROUTE = "EN_ROUTE", "En Route"
        ARRIVED = "ARRIVED", "Arrived"
        DIAGNOSING = "DIAGNOSING", "Diagnosing"
        QUOTE_PENDING = "QUOTE_PENDING", "Quote Pending"
        QUOTE_ACCEPTED = "QUOTE_ACCEPTED", "Quote Accepted"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        ON_THE_WAY = "ON_THE_WAY", "On The Way"  # Legacy / driver alias
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        REJECTED = "REJECTED", "Rejected"

    # Groups for filtering
    ACTIVE_STATUSES = [
        Status.PENDING, Status.ACCEPTED, Status.EN_ROUTE,
        Status.ARRIVED, Status.DIAGNOSING, Status.QUOTE_PENDING,
        Status.QUOTE_ACCEPTED, Status.IN_PROGRESS, Status.ON_THE_WAY,
    ]
    HISTORY_STATUSES = [Status.COMPLETED, Status.CANCELLED, Status.REJECTED]

    # Valid state transitions
    VALID_TRANSITIONS = {
        Status.PENDING: [Status.ACCEPTED, Status.CANCELLED, Status.REJECTED],
        Status.ACCEPTED: [Status.EN_ROUTE, Status.ON_THE_WAY, Status.IN_PROGRESS, Status.COMPLETED, Status.CANCELLED],
        Status.EN_ROUTE: [Status.ARRIVED, Status.CANCELLED],
        Status.ARRIVED: [Status.DIAGNOSING, Status.IN_PROGRESS, Status.CANCELLED],
        Status.DIAGNOSING: [Status.QUOTE_PENDING, Status.IN_PROGRESS, Status.CANCELLED],
        Status.QUOTE_PENDING: [Status.QUOTE_ACCEPTED, Status.DIAGNOSING, Status.CANCELLED],
        Status.QUOTE_ACCEPTED: [Status.IN_PROGRESS, Status.CANCELLED],
        Status.IN_PROGRESS: [Status.COMPLETED, Status.CANCELLED],
        Status.ON_THE_WAY: [Status.COMPLETED],  # Legacy driver path
        Status.COMPLETED: [],  # Terminal
        Status.CANCELLED: [],  # Terminal
        Status.REJECTED: [],   # Terminal
    }

    # Shortcut transitions only allowed for scheduled appointments
    APPOINTMENT_ONLY_TRANSITIONS = {
        (Status.ACCEPTED, Status.IN_PROGRESS),
        (Status.ACCEPTED, Status.COMPLETED),
    }

    # Parties
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="service_requests_as_driver",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_requests_as_provider",
    )
    technician = models.ForeignKey(
        "provider.Technician",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="jobs",
        help_text="Assigned technician (set by provider).",
    )

    # Request details
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requests",
    )
    vehicle = models.ForeignKey(
        "users.Vehicle",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_requests",
        help_text="Vehicle associated with this request.",
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    description = models.TextField(
        blank=True, default="",
        help_text="Brief description of the vehicle problem.",
    )
    photo_url = models.URLField(
        blank=True, default="",
        help_text="URL to photo of the issue (uploaded via S3 presigned URL).",
    )
    # Legacy image field kept for backward compatibility
    image = models.ImageField(
        upload_to="request_images/", null=True, blank=True,
        help_text="Optional photo of the issue (legacy).",
    )

    # Scheduling (unified: replaces separate Appointment model for driver app)
    is_scheduled = models.BooleanField(
        default=False,
        help_text="True for scheduled appointments, False for emergency requests.",
    )
    scheduled_time = models.DateTimeField(
        null=True, blank=True,
        help_text="When the service is scheduled for (if is_scheduled=True).",
    )

    # Geospatial
    incident_location = gis_models.PointField(
        srid=4326, null=True, blank=True,
        help_text="GPS coordinates of the incident.",
    )
    incident_address = models.CharField(
        max_length=500, blank=True, default="",
        help_text="Reverse-geocoded address.",
    )

    # ── V2 Two-Field State Machine ──
    class RequestStage(models.TextChoices):
        BROADCAST = "BROADCAST", "Broadcast (seeking provider)"
        ASSIGNED = "ASSIGNED", "Provider Assigned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        AWAITING_PAYMENT = "AWAITING_PAYMENT", "Awaiting Payment"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        DISPUTED = "DISPUTED", "Disputed"

    class JobStatus(models.TextChoices):
        EN_ROUTE = "EN_ROUTE", "En Route"
        ARRIVED = "ARRIVED", "Arrived"
        DIAGNOSING = "DIAGNOSING", "Diagnosing"
        REPAIRING = "REPAIRING", "Repairing"
        DONE = "DONE", "Done"

    request_stage = models.CharField(
        max_length=30,
        choices=RequestStage.choices,
        default=RequestStage.BROADCAST,
        db_index=True,
        help_text="Business lifecycle phase of the request.",
    )
    job_status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        null=True,
        blank=True,
        help_text="Technician physical status (only set during IN_PROGRESS stage).",
    )

    # ── Broadcast fields ──
    is_emergency = models.BooleanField(
        default=True,
        help_text="True for emergency requests, False for scheduled.",
    )
    broadcast_radius_km = models.DecimalField(
        max_digits=5, decimal_places=2, default=10.00,
        help_text="Current broadcast search radius in km.",
    )
    broadcast_expires_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When this broadcast expires if no provider accepts.",
    )
    eta_minutes = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Estimated time of arrival in minutes (set by provider on accept).",
    )

    # Idempotency
    idempotency_key = models.UUIDField(
        unique=True, null=True, blank=True,
        help_text="Client-generated UUID to prevent duplicate requests.",
    )

    # Audit timestamps
    accepted_at = models.DateTimeField(null=True, blank=True)
    technician_dispatched_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    job_started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completion_confirmed_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the driver confirmed job completion.",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)

    # Cancellation
    cancellation_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cancelled_requests",
        help_text="Who cancelled this request.",
    )

    # Finalization (filled by provider when closing a job)
    total_collected = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Total amount collected from the driver.",
    )
    payment_method_used = models.CharField(
        max_length=30, blank=True, default="",
        help_text="Payment method used (CASH, TELEBIRR, CBE, etc.).",
    )
    internal_notes = models.TextField(
        blank=True, default="",
        help_text="Provider's internal notes about the job.",
    )
    photo_urls = models.JSONField(
        default=list, blank=True,
        help_text="List of photo URLs for the issue (multi-photo support).",
    )

    class Meta:
        verbose_name = "Service Request"
        verbose_name_plural = "Service Requests"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["driver", "status"]),
            models.Index(fields=["provider", "status"]),
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["request_stage", "created_at"]),
            models.Index(fields=["provider", "request_stage"]),
            models.Index(fields=["broadcast_expires_at"]),
        ]

    def __str__(self):
        cat = self.category.name if self.category else "General"
        return f"Request #{self.pk} — {cat} ({self.status})"

    def clean(self):
        """Validate request creation constraints."""
        if self.pk is None:  # Only on creation
            # Check for active requests
            existing = ServiceRequest.objects.filter(
                driver=self.driver, status__in=self.ACTIVE_STATUSES,
            ).exists()
            if existing:
                raise ValidationError(
                    "You already have an active service request. "
                    "Please complete or cancel it before creating a new one."
                )

        # Validate scheduled time
        if self.is_scheduled and self.scheduled_time:
            from django.utils import timezone
            from datetime import timedelta
            if self.scheduled_time < timezone.now() + timedelta(hours=2):
                raise ValidationError(
                    "Scheduled requests must be at least 2 hours in the future."
                )

    def transition_to(self, new_status):
        """
        Enforce state machine transitions (legacy single-field).
        Raises ValidationError if the transition is invalid.
        Also keeps request_stage / job_status in sync.
        """
        valid = self.VALID_TRANSITIONS.get(self.status, [])
        if new_status not in valid:
            # Check for appointment-only shortcut transitions
            if not getattr(self, "is_scheduled", False) or (self.status, new_status) not in getattr(self, "APPOINTMENT_ONLY_TRANSITIONS", set()):
                raise ValidationError(
                    f"Invalid transition: {self.status} → {new_status}. "
                    f"Valid transitions: {[s.value for s in valid]}"
                )

        from django.utils import timezone

        now = timezone.now()

        if new_status == self.Status.ACCEPTED:
            self.accepted_at = now
            self.request_stage = self.RequestStage.ASSIGNED
        elif new_status in (self.Status.ON_THE_WAY, self.Status.EN_ROUTE):
            self.technician_dispatched_at = now
            self.request_stage = self.RequestStage.IN_PROGRESS
            self.job_status = self.JobStatus.EN_ROUTE
        elif new_status == self.Status.ARRIVED:
            self.arrived_at = now
            self.job_status = self.JobStatus.ARRIVED
        elif new_status == self.Status.DIAGNOSING:
            self.job_status = self.JobStatus.DIAGNOSING
        elif new_status == self.Status.QUOTE_PENDING:
            self.job_status = self.JobStatus.DIAGNOSING
        elif new_status == self.Status.QUOTE_ACCEPTED:
            self.request_stage = self.RequestStage.AWAITING_PAYMENT
        elif new_status == self.Status.IN_PROGRESS:
            self.job_started_at = now
            self.request_stage = self.RequestStage.IN_PROGRESS
            self.job_status = self.JobStatus.REPAIRING
        elif new_status == self.Status.COMPLETED:
            self.completed_at = now
            self.request_stage = self.RequestStage.COMPLETED
            self.job_status = self.JobStatus.DONE
        elif new_status == self.Status.CANCELLED:
            self.cancelled_at = now
            self.request_stage = self.RequestStage.CANCELLED
            self.job_status = None
        elif new_status == self.Status.REJECTED:
            self.request_stage = self.RequestStage.CANCELLED

        self.status = new_status
        self.save(update_fields=[
            "status", "request_stage", "job_status",
            "accepted_at", "arrived_at", "technician_dispatched_at",
            "job_started_at", "completed_at", "cancelled_at",
            "updated_at", "technician",
        ])


class Appointment(TimeStampedModel):
    """
    DEPRECATED: Scheduled service bookings.
    New requests use ServiceRequest with is_scheduled=True.
    Kept for backward compatibility with existing data.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING_CONFIRMATION", "Pending Confirmation"
        CONFIRMED = "CONFIRMED", "Confirmed"
        REJECTED = "REJECTED", "Rejected"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments_as_driver",
    )
    garage = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appointments_as_garage",
    )
    service_type = models.CharField(max_length=100)
    scheduled_date = models.DateTimeField()
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )
    notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Appointment"
        verbose_name_plural = "Appointments"
        ordering = ["scheduled_date"]
        indexes = [
            models.Index(fields=["garage", "status", "scheduled_date"]),
        ]

    def __str__(self):
        return f"Appointment: {self.driver} → {self.garage} on {self.scheduled_date}"

    def clean(self):
        """Ensure appointment is at least 2 hours in the future."""
        from django.utils import timezone
        from datetime import timedelta

        if self.scheduled_date and self.scheduled_date < timezone.now() + timedelta(hours=2):
            raise ValidationError(
                "Appointments must be booked at least 2 hours in advance."
            )


class Review(TimeStampedModel):
    """Driver feedback and rating for a completed service."""

    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="review",
    )
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_given",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_received",
    )
    rating = models.PositiveSmallIntegerField(
        help_text="1-5 star rating.",
    )
    tags = models.JSONField(
        default=list, blank=True,
        help_text='e.g. ["Professional", "Fair Price", "Fast Service"]',
    )
    comment = models.TextField(blank=True, default="")

    # Provider reply
    reply_message = models.TextField(
        blank=True, default="",
        help_text="Provider's reply to this review.",
    )
    reply_at = models.DateTimeField(null=True, blank=True)
    is_resolved = models.BooleanField(
        default=False,
        help_text="Whether the provider considers this issue resolved.",
    )

    class Meta:
        verbose_name = "Review"
        verbose_name_plural = "Reviews"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Review: {self.driver} → {self.provider} ({self.rating}★)"

    def clean(self):
        if self.rating < 1 or self.rating > 5:
            raise ValidationError("Rating must be between 1 and 5.")
        if self.service_request.status != ServiceRequest.Status.COMPLETED:
            raise ValidationError("Can only review completed requests.")

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update provider's cached average rating
        self._update_provider_rating()

    def _update_provider_rating(self):
        """Recalculate and cache the provider's average rating."""
        from django.db.models import Avg, Count

        profile = self.provider.provider_profile
        stats = Review.objects.filter(provider=self.provider).aggregate(
            avg=Avg("rating"), count=Count("id")
        )
        profile.rating_avg = stats["avg"] or 0
        profile.rating_count = stats["count"] or 0
        profile.save(update_fields=["rating_avg", "rating_count"])


class FavoriteProvider(TimeStampedModel):
    """Driver's bookmarked / favorite service providers."""

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorite_providers",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorited_by",
    )
    order = models.PositiveIntegerField(default=0, help_text="Sort order for display.")

    class Meta:
        verbose_name = "Favorite Provider"
        verbose_name_plural = "Favorite Providers"
        unique_together = ("driver", "provider")
        ordering = ["order", "-created_at"]

    def __str__(self):
        return f"{self.driver} ♥ {self.provider}"


class CommonIssuePrice(TimeStampedModel):
    """
    Standard pricing for common vehicle issues posted by providers.
    Displayed on provider profiles for price comparison.
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="common_issue_prices",
    )
    issue_name = models.CharField(
        max_length=200,
        help_text="e.g., Flat Tire Repair, Battery Jump Start, Oil Change",
    )
    price = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Price in ETB.",
    )
    description = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Common Issue Price"
        verbose_name_plural = "Common Issue Prices"
        unique_together = ("provider", "issue_name")
        ordering = ["issue_name"]

    def __str__(self):
        return f"{self.issue_name}: {self.price} ETB ({self.provider})"


class JobBroadcastOffer(TimeStampedModel):
    """
    Tracks which providers were offered each broadcast request.
    Enables multi-provider competition and response analytics.
    """

    class Response(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    job = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="broadcast_offers",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_offers",
    )
    offered_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    response = models.CharField(
        max_length=20, choices=Response.choices, default=Response.PENDING,
    )
    eta_minutes = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Provider's estimated arrival time.",
    )

    class Meta:
        verbose_name = "Broadcast Offer"
        verbose_name_plural = "Broadcast Offers"
        unique_together = ("job", "provider")
        ordering = ["-offered_at"]
        indexes = [
            models.Index(fields=["job", "response"]),
            models.Index(fields=["provider", "response"]),
        ]

    def __str__(self):
        return f"Offer: Job #{self.job_id} → {self.provider} ({self.response})"


class DriverPayment(TimeStampedModel):
    """
    Payment record for a service request.
    Supports Chapa, Telebirr, CBE, and cash payments.
    Includes escrow holding for digital payments.
    """

    class Method(models.TextChoices):
        CHAPA = "CHAPA", "Chapa"
        TELEBIRR = "TELEBIRR", "Telebirr"
        CBE = "CBE", "CBE Birr"
        CASH = "CASH", "Cash"
        MANUAL = "MANUAL", "Manual (Cash/Direct)"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        HOLD = "HOLD", "Held in Escrow"
        RELEASED = "RELEASED", "Released to Provider"
        COMPLETED = "COMPLETED", "Completed"
        REFUNDED = "REFUNDED", "Refunded"
        DISPUTED = "DISPUTED", "Disputed"
        FAILED = "FAILED", "Failed"

    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    quote = models.ForeignKey(
        "provider.ServiceQuote",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment",
    )
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments_made",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments_received",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Platform commission deducted.",
    )
    provider_payout = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Amount paid out to provider (amount - commission).",
    )
    method = models.CharField(max_length=20, choices=Method.choices)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING,
    )

    # Chapa / gateway transaction details
    chapa_tx_ref = models.CharField(
        max_length=255, unique=True, null=True, blank=True,
        help_text="Payment gateway transaction reference.",
    )
    chapa_checkout_url = models.URLField(blank=True, default="")
    chapa_response = models.JSONField(null=True, blank=True)

    # Escrow timestamps
    held_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When funds were held in escrow.",
    )
    released_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When funds were released to provider.",
    )
    refunded_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When refund was processed.",
    )

    class Meta:
        verbose_name = "Driver Payment"
        verbose_name_plural = "Driver Payments"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["driver", "status"]),
            models.Index(fields=["provider", "status"]),
            models.Index(fields=["chapa_tx_ref"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"Payment #{self.pk}: {self.driver} → {self.provider} — {self.amount} ETB ({self.status})"

