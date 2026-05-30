"""
Quote Engine — handles quote lifecycle, negotiation, and inventory reservation.

Lifecycle:
  DRAFT → SENT → ACCEPTED / REJECTED / REVISED / EXPIRED
  ACCEPTED → FINALIZED (on job completion)
  REJECTED → REVISED → ACCEPTED / REJECTED
"""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from django.db import transaction
from django.utils import timezone

from apps.core.models import AuditLog
from apps.inventory.models import InventoryReservation, SparePart
from apps.notifications.models import Notification
from apps.provider.models import ServiceQuote, ServiceQuoteItem

logger = logging.getLogger(__name__)


@dataclass
class QuoteResult:
    success: bool
    quote: Optional[ServiceQuote] = None
    error: str = ""
    error_code: str = ""


class QuoteEngine:
    """Centralised quote business logic."""

    # Default expiry windows
    EMERGENCY_EXPIRY = timedelta(minutes=15)
    SCHEDULED_EXPIRY = timedelta(hours=24)
    MULTI_QUOTE_EXPIRY = timedelta(hours=2)

    @staticmethod
    @transaction.atomic
    def submit_quote(quote_id: int, provider) -> QuoteResult:
        """
        Submit a DRAFT quote to the driver.
        Creates soft inventory reservations for PART items.
        Sets expiry based on job type.
        """
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                provider=provider,
                status=ServiceQuote.Status.DRAFT,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(
                success=False,
                error="Quote not found or not in draft state.",
                error_code="NOT_FOUND",
            )

        # Recalculate totals
        quote.recalculate_total()

        # Determine expiry
        sr = quote.job
        if sr.is_emergency:
            expires_at = timezone.now() + QuoteEngine.EMERGENCY_EXPIRY
        else:
            expires_at = timezone.now() + QuoteEngine.SCHEDULED_EXPIRY

        # Create soft reservations for parts
        for item in quote.items.filter(
            item_type=ServiceQuoteItem.ItemType.PART,
            spare_part__isnull=False,
        ):
            part = SparePart.objects.select_for_update().get(pk=item.spare_part_id)
            available = part.available_quantity
            if available < item.quantity:
                return QuoteResult(
                    success=False,
                    error=f"Insufficient stock for '{part.name}': need {item.quantity}, available {available}.",
                    error_code="INSUFFICIENT_STOCK",
                )
            InventoryReservation.objects.create(
                spare_part=part,
                quote=quote,
                quantity_reserved=item.quantity,
                status=InventoryReservation.Status.SOFT,
                expires_at=expires_at,
            )

        # Update quote
        quote.status = ServiceQuote.Status.SENT
        quote.submitted_at = timezone.now()
        quote.expires_at = expires_at
        quote.calculate_transparency_score()
        quote.save(update_fields=[
            "status", "submitted_at", "expires_at",
            "transparency_score", "updated_at",
        ])

        # Transition job to QUOTE_PENDING
        from apps.services.models import ServiceRequest
        if sr.status in (
            ServiceRequest.Status.DIAGNOSING,
            ServiceRequest.Status.ARRIVED,
        ):
            sr.transition_to(ServiceRequest.Status.QUOTE_PENDING)

        # Notify driver
        from apps.core.push_utils import create_and_push
        create_and_push(
            user=sr.driver,
            title="Quote Received",
            body=f"A quote for {quote.total_amount} ETB is ready for review.",
            notif_type=Notification.Type.QUOTE,
            related_id=quote.pk,
            related_type="service_quote",
        )

        logger.info(f"Quote #{quote.pk} submitted for Job #{sr.pk}")
        return QuoteResult(success=True, quote=quote)

    @staticmethod
    @transaction.atomic
    def approve_quote(quote_id: int, driver) -> QuoteResult:
        """
        Driver approves a quote.
        Converts soft reservations to hard deductions.
        Triggers payment hold.
        """
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                status=ServiceQuote.Status.SENT,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(
                success=False,
                error="Quote not found or already processed.",
                error_code="NOT_FOUND",
            )

        sr = quote.job
        if sr.driver != driver:
            return QuoteResult(
                success=False,
                error="Only the driver can approve this quote.",
                error_code="FORBIDDEN",
            )

        # Check expiry
        if quote.expires_at and timezone.now() > quote.expires_at:
            quote.status = ServiceQuote.Status.EXPIRED
            quote.save(update_fields=["status", "updated_at"])
            # Release soft reservations
            InventoryReservation.objects.filter(
                quote=quote,
                status=InventoryReservation.Status.SOFT,
            ).update(status=InventoryReservation.Status.RELEASED)
            return QuoteResult(
                success=False,
                error="This quote has expired.",
                error_code="QUOTE_EXPIRED",
            )

        # Convert soft reservations to hard deductions
        for reservation in InventoryReservation.objects.filter(
            quote=quote,
            status=InventoryReservation.Status.SOFT,
        ).select_related("spare_part"):
            part = SparePart.objects.select_for_update().get(pk=reservation.spare_part_id)
            if part.quantity < reservation.quantity_reserved:
                return QuoteResult(
                    success=False,
                    error=f"Insufficient stock for '{part.name}'.",
                    error_code="INSUFFICIENT_STOCK",
                )
            part.quantity -= reservation.quantity_reserved
            part.save(update_fields=["quantity", "updated_at"])
            reservation.status = InventoryReservation.Status.HARD
            reservation.save(update_fields=["status"])

        now = timezone.now()
        quote.status = ServiceQuote.Status.APPROVED
        quote.approved_at = now
        quote.responded_at = now
        quote.driver_response = ServiceQuote.DriverResponse.ACCEPTED
        quote.save(update_fields=[
            "status", "approved_at", "responded_at",
            "driver_response", "updated_at",
        ])

        # Transition job
        from apps.services.models import ServiceRequest
        sr.transition_to(ServiceRequest.Status.QUOTE_ACCEPTED)

        # Notify provider
        from apps.core.push_utils import create_and_push
        create_and_push(
            user=quote.provider,
            title="Quote Approved",
            body=f"Driver approved your quote of {quote.total_amount} ETB. You may proceed.",
            notif_type=Notification.Type.QUOTE,
            related_id=quote.pk,
            related_type="service_quote",
        )

        AuditLog.objects.create(
            actor=driver,
            action="quote.approved",
            resource_type="ServiceQuote",
            resource_id=quote.pk,
            new_value={"total_amount": str(quote.total_amount)},
        )

        logger.info(f"Quote #{quote.pk} approved by driver {driver.pk}")
        return QuoteResult(success=True, quote=quote)

    @staticmethod
    @transaction.atomic
    def reject_quote(
        quote_id: int,
        driver,
        reason: str = "",
        counter_amount: float = None,
    ) -> QuoteResult:
        """
        Driver rejects a quote, optionally with a counter-offer amount.
        Releases soft reservations.
        """
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                status=ServiceQuote.Status.SENT,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(
                success=False,
                error="Quote not found or already processed.",
                error_code="NOT_FOUND",
            )

        sr = quote.job
        if sr.driver != driver:
            return QuoteResult(
                success=False,
                error="Only the driver can reject this quote.",
                error_code="FORBIDDEN",
            )

        now = timezone.now()
        quote.status = ServiceQuote.Status.REJECTED
        quote.rejected_at = now
        quote.responded_at = now
        quote.rejection_reason = reason

        if counter_amount is not None:
            quote.driver_response = ServiceQuote.DriverResponse.COUNTER
            quote.driver_counter_amount = counter_amount
        else:
            quote.driver_response = ServiceQuote.DriverResponse.REJECTED

        quote.save(update_fields=[
            "status", "rejected_at", "responded_at",
            "rejection_reason", "driver_response",
            "driver_counter_amount", "updated_at",
        ])

        # Release soft reservations
        InventoryReservation.objects.filter(
            quote=quote,
            status=InventoryReservation.Status.SOFT,
        ).update(status=InventoryReservation.Status.RELEASED)

        # Notify provider
        from apps.core.push_utils import create_and_push
        body = f"Driver rejected your quote."
        if counter_amount:
            body += f" They suggested {counter_amount} ETB."
        create_and_push(
            user=quote.provider,
            title="Quote Rejected",
            body=body,
            notif_type=Notification.Type.QUOTE,
            related_id=quote.pk,
            related_type="service_quote",
        )

        logger.info(f"Quote #{quote.pk} rejected by driver {driver.pk}")
        return QuoteResult(success=True, quote=quote)

    # Maximum allowed revisions per quote
    MAX_REVISIONS = 1

    @staticmethod
    @transaction.atomic
    def revise_quote(quote_id: int, provider) -> QuoteResult:
        """
        Provider revises a rejected quote.
        Creates a revision snapshot and resets to DRAFT for editing.
        
        LIMITATION: Only one revision cycle allowed per quote.
        After a second rejection, no more revisions can be submitted.
        """
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                provider=provider,
                status=ServiceQuote.Status.REJECTED,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(
                success=False,
                error="Quote not found or not in rejected state.",
                error_code="NOT_FOUND",
            )

        # ENFORCE: Maximum one revision cycle
        # Check if this quote has already been revised (version > 1)
        if quote.version > 1:
            return QuoteResult(
                success=False,
                error="This quote has already been revised. A new quote must be created.",
                error_code="MAX_REVISIONS_EXCEEDED",
            )

        # Also check existing revisions count
        from apps.provider.models import QuoteRevision
        existing_revisions = QuoteRevision.objects.filter(original_quote=quote).count()
        if existing_revisions >= QuoteEngine.MAX_REVISIONS:
            return QuoteResult(
                success=False,
                error="Maximum revision limit reached. A new quote must be created.",
                error_code="MAX_REVISIONS_EXCEEDED",
            )

        # Create revision snapshot
        snapshot = {
            "version": quote.version,
            "total_amount": str(quote.total_amount),
            "total_labor": str(quote.total_labor),
            "total_parts": str(quote.total_parts),
            "total_fees": str(quote.total_fees),
            "discount": str(quote.discount),
            "items": list(quote.items.values(
                "item_type", "description", "quantity",
                "unit_price", "line_total",
            )),
        }
        QuoteRevision.objects.create(
            original_quote=quote,
            revision_number=quote.version,
            snapshot_json=snapshot,
            created_by=provider,
            reason=quote.rejection_reason,
        )

        quote.status = ServiceQuote.Status.REVISED
        quote.version += 1
        quote.save(update_fields=["status", "version", "updated_at"])

        logger.info(f"Quote #{quote.pk} revised to v{quote.version}")
        return QuoteResult(success=True, quote=quote)

    @staticmethod
    @transaction.atomic
    def expire_quote(quote_id: int) -> QuoteResult:
        """Expire a sent quote that has passed its deadline."""
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                status=ServiceQuote.Status.SENT,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(success=False, error="Quote not found.")

        quote.status = ServiceQuote.Status.EXPIRED
        quote.save(update_fields=["status", "updated_at"])

        # Release soft reservations
        InventoryReservation.objects.filter(
            quote=quote,
            status=InventoryReservation.Status.SOFT,
        ).update(status=InventoryReservation.Status.RELEASED)

        logger.info(f"Quote #{quote.pk} expired")
        return QuoteResult(success=True, quote=quote)

    @staticmethod
    @transaction.atomic
    def finalize_quote(quote_id: int, actual_amount: float = None) -> QuoteResult:
        """Mark quote as finalized on job completion."""
        try:
            quote = ServiceQuote.objects.select_for_update().get(
                pk=quote_id,
                status=ServiceQuote.Status.APPROVED,
            )
        except ServiceQuote.DoesNotExist:
            return QuoteResult(success=False, error="Approved quote not found.")

        quote.status = ServiceQuote.Status.FINALIZED
        quote.finalized_amount = actual_amount or quote.total_amount
        quote.save(update_fields=["status", "finalized_amount", "updated_at"])

        logger.info(f"Quote #{quote.pk} finalized at {quote.finalized_amount} ETB")
        return QuoteResult(success=True, quote=quote)
