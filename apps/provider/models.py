"""
Provider Web App models.

Includes:
- Technician: Staff members assigned to jobs
- ProviderService: Custom service catalog with pricing
- RevenueTransaction: Revenue journal (app jobs + walk-ins)
- ChatMessage: In-job messaging between provider and driver
- SupportThread: Support/dispute conversation threads
- SupportMessage: Messages within support threads
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Technician(TimeStampedModel):
    """
    A staff member / "Hero" working for a service provider.
    Can be assigned to specific jobs.

    V2: Linked to a User account (role=TECHNICIAN) for independent mobile login.
    The provider creates the tech → system auto-generates a User + 6-digit PIN.
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="technicians",
        limit_choices_to={"role": "SERVICE_PROVIDER"},
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="technician_profile",
        null=True,
        blank=True,
        help_text="Linked User account for technician login (role=TECHNICIAN).",
    )
    full_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=15, blank=True, default="")
    assigned_vehicle_plate = models.CharField(
        max_length=20, blank=True, default="",
        help_text="License plate of the vehicle assigned to this technician.",
    )
    specialties = models.JSONField(
        default=list, blank=True,
        help_text='e.g. ["towing", "electrician", "tire_change"]',
    )
    photo_url = models.URLField(blank=True, default="")
    rating = models.DecimalField(
        max_digits=3, decimal_places=2, default=0.00,
    )
    jobs_completed = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class CurrentStatus(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        EN_ROUTE = "EN_ROUTE", "En Route"
        ON_JOB = "ON_JOB", "On Job"
        BREAK = "BREAK", "On Break"
        OFF_DUTY = "OFF_DUTY", "Off Duty"

    current_status = models.CharField(
        max_length=15,
        choices=CurrentStatus.choices,
        default=CurrentStatus.OFF_DUTY,
    )
    current_job = models.ForeignKey(
        "services.ServiceRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_technician_current",
        help_text="Currently active job for this technician.",
    )

    class Meta:
        verbose_name = "Technician"
        verbose_name_plural = "Technicians"
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.provider})"


class ProviderService(TimeStampedModel):
    """
    A service in the provider's catalog.
    Can be system-standard (linked to ServiceCategory) or custom.
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="provider_services",
    )
    category = models.ForeignKey(
        "services.ServiceCategory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="provider_services",
        help_text="System-standard category, if applicable.",
    )
    name = models.CharField(max_length=200)
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Base price in ETB. Null = 'Contact for price'.",
    )
    is_visible = models.BooleanField(
        default=True,
        help_text="Whether this service is visible to drivers.",
    )
    is_custom = models.BooleanField(
        default=False,
        help_text="True for custom services added by the provider.",
    )

    class Meta:
        verbose_name = "Provider Service"
        verbose_name_plural = "Provider Services"
        ordering = ["name"]
        unique_together = ("provider", "name")

    def __str__(self):
        price = f"{self.base_price} ETB" if self.base_price else "TBD"
        return f"{self.name} — {price} ({self.provider})"


class RevenueTransaction(TimeStampedModel):
    """
    Revenue journal entry. Records income from both app jobs and manual walk-ins.
    """

    class Type(models.TextChoices):
        APP = "APP", "App Job"
        WALK_IN = "WALK_IN", "Walk-in Customer"

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="revenue_transactions",
    )
    job = models.OneToOneField(
        "services.ServiceRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revenue_entry",
        help_text="Linked service request (null for walk-ins).",
    )
    technician = models.ForeignKey(
        Technician,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revenue_entries",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(
        max_length=30, blank=True, default="CASH",
        help_text="CASH, TELEBIRR, CBE, etc.",
    )
    type = models.CharField(
        max_length=10,
        choices=Type.choices,
        default=Type.APP,
    )
    service_provided = models.CharField(
        max_length=200, blank=True, default="",
        help_text="Description of service (mainly for walk-ins).",
    )
    date = models.DateTimeField(
        help_text="When the revenue was earned.",
    )
    internal_notes = models.TextField(
        blank=True, default="",
        help_text="Provider's private notes about the job or walk-in.",
    )

    class Meta:
        verbose_name = "Revenue Transaction"
        verbose_name_plural = "Revenue Transactions"
        ordering = ["-date"]
        indexes = [
            models.Index(fields=["provider", "date"]),
            models.Index(fields=["provider", "type"]),
        ]

    def __str__(self):
        return f"{self.type}: {self.amount} ETB — {self.provider} ({self.date})"


class ChatMessage(TimeStampedModel):
    """
    In-job chat message between provider and driver.
    Only active during ACCEPTED/EN_ROUTE/ARRIVED/IN_PROGRESS states.
    """

    job = models.ForeignKey(
        "services.ServiceRequest",
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
    )
    content = models.TextField()

    class Meta:
        verbose_name = "Chat Message"
        verbose_name_plural = "Chat Messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["job", "created_at"]),
        ]

    def __str__(self):
        return f"Msg by {self.sender} on Job #{self.job_id}"


class SupportThread(TimeStampedModel):
    """
    Support or dispute conversation thread between any two parties.
    Used for admin↔provider, admin↔driver, and provider↔driver disputes.
    """

    class ThreadType(models.TextChoices):
        SUPPORT = "SUPPORT", "Support"
        DISPUTE = "DISPUTE", "Dispute"

    class ThreadStatus(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    thread_type = models.CharField(
        max_length=20, choices=ThreadType.choices, default=ThreadType.SUPPORT,
    )
    status = models.CharField(
        max_length=20, choices=ThreadStatus.choices, default=ThreadStatus.OPEN,
    )
    initiator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="initiated_threads",
    )
    participant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="participating_threads",
    )
    related_job = models.ForeignKey(
        "services.ServiceRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="support_threads",
        help_text="Optional linked service request (for disputes).",
    )
    subject = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Support Thread"
        verbose_name_plural = "Support Threads"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["initiator", "status"]),
            models.Index(fields=["participant", "status"]),
        ]

    def __str__(self):
        return f"{self.thread_type} #{self.pk}: {self.initiator} ↔ {self.participant}"


class SupportMessage(TimeStampedModel):
    """Message within a support/dispute thread."""

    thread = models.ForeignKey(
        SupportThread,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_messages_sent",
    )
    content = models.TextField()
    attachment_url = models.URLField(
        blank=True, default="",
        help_text="URL to attached file (image, PDF, etc.).",
    )

    class Meta:
        verbose_name = "Support Message"
        verbose_name_plural = "Support Messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["thread", "created_at"]),
        ]

    def __str__(self):
        return f"Msg by {self.sender} in Thread #{self.thread_id}"


class ServiceQuote(TimeStampedModel):
    """
    V2 Quote Engine — an itemised quote created by a technician during a job.

    Lifecycle:
      DRAFT → SUBMITTED → ACCEPTED / REJECTED / REVISED / EXPIRED
      ACCEPTED → FINALIZED (on job completion)
      REJECTED → REVISED → ACCEPTED / REJECTED (one revision allowed)

    Supports counter-offers: driver can suggest an amount on rejection.
    """

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent to Driver"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        REVISED = "REVISED", "Revised"
        EXPIRED = "EXPIRED", "Expired"
        FINALIZED = "FINALIZED", "Finalized"

    class DriverResponse(models.TextChoices):
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        COUNTER = "COUNTER", "Counter-offer"

    job = models.ForeignKey(
        "services.ServiceRequest",
        on_delete=models.CASCADE,
        related_name="quotes",
    )
    technician = models.ForeignKey(
        Technician,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quotes",
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quotes_created",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    version = models.PositiveIntegerField(
        default=1,
        help_text="Incremented on each revision.",
    )
    notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")

    # Totals (cached — recalculated from line items)
    total_labor = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_parts = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_fees = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="Grand total (labor + parts + fees - discount).",
    )
    currency = models.CharField(max_length=3, default="ETB")

    # Transparency scoring (0-100)
    transparency_score = models.PositiveIntegerField(
        default=0,
        help_text="Auto-calculated trust score based on itemization, provider history, etc.",
    )

    # Timestamps
    submitted_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Quote expires after this time.",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    responded_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the driver last responded.",
    )

    # Driver counter-offer
    driver_response = models.CharField(
        max_length=20,
        choices=DriverResponse.choices,
        blank=True, default="",
    )
    driver_counter_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Amount suggested by driver in counter-offer.",
    )

    # Payment linkage
    payment_hold_ref = models.CharField(
        max_length=255, blank=True, default="",
        help_text="Chapa/gateway payment hold reference.",
    )
    finalized_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Actual final amount (may differ from quoted if adjustments made).",
    )

    class Meta:
        verbose_name = "Service Quote"
        verbose_name_plural = "Service Quotes"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["job", "status"]),
            models.Index(fields=["expires_at", "status"]),
        ]

    def __str__(self):
        return f"Quote #{self.pk} v{self.version} for Job #{self.job_id} ({self.status})"

    def recalculate_total(self):
        """Re-sum line items by type and persist."""
        from django.db.models import Sum, Q
        items = self.items.all()
        self.total_labor = items.filter(
            item_type=ServiceQuoteItem.ItemType.LABOR,
        ).aggregate(t=Sum("line_total"))["t"] or 0
        self.total_parts = items.filter(
            item_type=ServiceQuoteItem.ItemType.PART,
        ).aggregate(t=Sum("line_total"))["t"] or 0
        self.total_fees = items.filter(
            item_type=ServiceQuoteItem.ItemType.FEE,
        ).aggregate(t=Sum("line_total"))["t"] or 0
        self.discount = items.filter(
            item_type=ServiceQuoteItem.ItemType.DISCOUNT,
        ).aggregate(t=Sum("line_total"))["t"] or 0
        self.total_amount = self.total_labor + self.total_parts + self.total_fees - self.discount
        self.save(update_fields=[
            "total_labor", "total_parts", "total_fees",
            "discount", "total_amount", "updated_at",
        ])
        return self.total_amount

    def calculate_transparency_score(self):
        """Auto-calculate transparency score (0-100)."""
        score = 0
        # Itemized (each service listed separately): +30
        if self.items.count() > 1:
            score += 30
        # Parts named and sourced: +20
        if self.items.filter(item_type=ServiceQuoteItem.ItemType.PART).exists():
            score += 20
        # Provider has 10+ completed jobs: +20
        from apps.services.models import ServiceRequest
        completed = ServiceRequest.objects.filter(
            provider=self.provider,
            status=ServiceRequest.Status.COMPLETED,
        ).count()
        if completed >= 10:
            score += 20
        # No dispute history: +20
        from apps.services.models import ServiceRequest as SR
        disputes = SR.objects.filter(
            provider=self.provider,
            request_stage=SR.RequestStage.DISPUTED,
        ).count()
        if disputes == 0:
            score += 20
        # Response time bonus: +10 (calculated externally)
        self.transparency_score = min(score, 100)
        self.save(update_fields=["transparency_score", "updated_at"])
        return self.transparency_score


class ServiceQuoteItem(TimeStampedModel):
    """
    A line item within a ServiceQuote.
    Can reference a spare part (auto-deducted from inventory on approval)
    or be a labour / fee / discount charge.
    """

    class ItemType(models.TextChoices):
        PART = "PART", "Spare Part"
        LABOR = "LABOR", "Labour"
        FEE = "FEE", "Fee"
        DISCOUNT = "DISCOUNT", "Discount"
        CUSTOM = "CUSTOM", "Custom Charge"

    class PartSource(models.TextChoices):
        OWN_STOCK = "OWN_STOCK", "Own Stock"
        ORDER_PENDING = "ORDER_PENDING", "Order Pending"
        DRIVER_SUPPLIED = "DRIVER_SUPPLIED", "Driver Supplied"

    quote = models.ForeignKey(
        ServiceQuote,
        on_delete=models.CASCADE,
        related_name="items",
    )
    item_type = models.CharField(
        max_length=10,
        choices=ItemType.choices,
        default=ItemType.CUSTOM,
    )
    spare_part = models.ForeignKey(
        "inventory.SparePart",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quote_items",
        help_text="Link to inventory item (for PART type). Auto-deducted on approval.",
    )
    part_source = models.CharField(
        max_length=20,
        choices=PartSource.choices,
        blank=True, default="",
        help_text="Where the part is sourced from.",
    )
    is_oem = models.BooleanField(
        default=False,
        help_text="True if this is an OEM (original manufacturer) part.",
    )
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        help_text="quantity × unit_price. Set on save.",
    )

    class Meta:
        verbose_name = "Quote Item"
        verbose_name_plural = "Quote Items"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.description} ×{self.quantity} = {self.line_total} ETB"

    def save(self, *args, **kwargs):
        self.line_total = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class QuoteRevision(TimeStampedModel):
    """
    Immutable snapshot of a quote at the time of revision.
    Preserves the full quote data for audit and dispute resolution.
    """

    original_quote = models.ForeignKey(
        ServiceQuote,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision_number = models.PositiveIntegerField()
    snapshot_json = models.JSONField(
        help_text="Full serialized quote data at the time of revision.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="quote_revisions",
    )
    reason = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Quote Revision"
        verbose_name_plural = "Quote Revisions"
        unique_together = ("original_quote", "revision_number")
        ordering = ["revision_number"]

    def __str__(self):
        return f"Revision {self.revision_number} of Quote #{self.original_quote_id}"


class ProviderAvailability(models.Model):
    """
    Weekly recurring availability schedule for a provider.
    Each row = one day-of-week slot. Multiple rows per day allowed (e.g., split shift).
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="availability_slots",
        limit_choices_to={"role": "SERVICE_PROVIDER"},
    )
    day_of_week = models.PositiveSmallIntegerField(
        help_text="0=Monday, 6=Sunday.",
    )
    open_time = models.TimeField()
    close_time = models.TimeField()
    is_available = models.BooleanField(default=True)
    max_concurrent_jobs = models.PositiveSmallIntegerField(
        default=3,
        help_text="Maximum simultaneous jobs in this slot.",
    )

    class Meta:
        verbose_name = "Provider Availability"
        verbose_name_plural = "Provider Availabilities"
        ordering = ["day_of_week", "open_time"]
        unique_together = ("provider", "day_of_week", "open_time")

    def __str__(self):
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        day = days[self.day_of_week] if self.day_of_week < 7 else "?"
        return f"{self.provider}: {day} {self.open_time}–{self.close_time}"


class ProviderUnavailability(TimeStampedModel):
    """
    One-off unavailability dates (holidays, closures).
    Overrides the recurring ProviderAvailability for that date.
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="unavailability_dates",
        limit_choices_to={"role": "SERVICE_PROVIDER"},
    )
    date = models.DateField()
    reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Provider Unavailability"
        verbose_name_plural = "Provider Unavailabilities"
        unique_together = ("provider", "date")
        ordering = ["date"]

    def __str__(self):
        return f"{self.provider}: unavailable on {self.date}"
