"""
Spare parts inventory models.

Providers (primarily garages) can manage their spare parts inventory.
Drivers can browse available parts with prices.
Includes inventory reservation for quote-based locking.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class SparePartCategory(models.Model):
    """Categories for organizing spare parts."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "Spare Part Category"
        verbose_name_plural = "Spare Part Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class SparePart(TimeStampedModel):
    """
    Individual spare part listing by a provider (workshop inventory).
    Quantity increases when restocked, decreases when used in jobs.
    Supports soft/hard reservation via InventoryReservation.
    """

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="spare_parts",
    )
    category = models.ForeignKey(
        SparePartCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="parts",
    )
    name = models.CharField(max_length=200)
    sku = models.CharField(
        max_length=100, blank=True, default="",
        help_text="Provider's internal SKU or part number.",
    )
    price = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text="Selling price in ETB.",
    )
    unit_cost = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Provider's cost price in ETB (private).",
    )
    quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(
        default=3,
        help_text="Alert provider when stock falls to or below this number.",
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(
        default=True,
        help_text="Soft-delete: inactive parts hidden from searches.",
    )
    last_restocked_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When stock was last replenished.",
    )

    class Meta:
        verbose_name = "Spare Part"
        verbose_name_plural = "Spare Parts"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["provider", "category"]),
            models.Index(fields=["provider", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} — {self.price} ETB (qty: {self.quantity})"

    @property
    def is_available(self):
        return self.quantity > 0 and self.is_active

    @property
    def is_low_stock(self):
        return self.quantity <= self.low_stock_threshold

    @property
    def available_quantity(self):
        """Quantity minus soft reservations."""
        reserved = self.reservations.filter(
            status=InventoryReservation.Status.SOFT,
        ).aggregate(
            total=models.Sum("quantity_reserved"),
        )["total"] or 0
        return max(self.quantity - reserved, 0)


class InventoryReservation(TimeStampedModel):
    """
    Reservation of inventory during the quote lifecycle.

    Lifecycle:
      SOFT  — Created when quote is SUBMITTED (stock flagged, not deducted)
      HARD  — Converted when quote is ACCEPTED (stock actually deducted)
      RELEASED — Released when quote REJECTED / EXPIRED / job CANCELLED
    """

    class Status(models.TextChoices):
        SOFT = "SOFT", "Soft Reservation"
        HARD = "HARD", "Hard Deduction"
        RELEASED = "RELEASED", "Released"

    spare_part = models.ForeignKey(
        SparePart,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    quote = models.ForeignKey(
        "provider.ServiceQuote",
        on_delete=models.CASCADE,
        related_name="inventory_reservations",
    )
    quantity_reserved = models.PositiveIntegerField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.SOFT,
    )
    expires_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Soft reservations expire when the quote expires.",
    )

    class Meta:
        verbose_name = "Inventory Reservation"
        verbose_name_plural = "Inventory Reservations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["spare_part", "status"]),
            models.Index(fields=["quote", "status"]),
            models.Index(fields=["expires_at", "status"]),
        ]

    def __str__(self):
        return (
            f"Reservation: {self.quantity_reserved}x {self.spare_part.name} "
            f"for Quote #{self.quote_id} ({self.status})"
        )
