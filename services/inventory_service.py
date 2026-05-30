"""
Inventory service — manages spare part stock, reservations, and low-stock alerts.
"""

import logging

from django.db import transaction
from django.utils import timezone

from apps.inventory.models import InventoryReservation, SparePart
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


class InventoryService:
    """Centralised inventory management logic."""

    @staticmethod
    @transaction.atomic
    def create_soft_reservation(spare_part_id: int, quote, quantity: int, expires_at=None):
        """
        Create a SOFT reservation during quote submission.
        Does not deduct stock, but flags it as reserved.
        """
        part = SparePart.objects.select_for_update().get(pk=spare_part_id)
        available = part.available_quantity

        if available < quantity:
            raise ValueError(
                f"Insufficient stock for '{part.name}': "
                f"need {quantity}, available {available}."
            )

        reservation = InventoryReservation.objects.create(
            spare_part=part,
            quote=quote,
            quantity_reserved=quantity,
            status=InventoryReservation.Status.SOFT,
            expires_at=expires_at or quote.expires_at,
        )

        logger.info(
            f"Soft reservation: {quantity}x {part.name} for Quote #{quote.pk}"
        )
        return reservation

    @staticmethod
    @transaction.atomic
    def convert_to_hard_deduction(reservation_id: int):
        """
        Convert a SOFT reservation to HARD (actual stock deduction).
        Called when a quote is approved.
        """
        reservation = InventoryReservation.objects.select_for_update().get(
            pk=reservation_id,
            status=InventoryReservation.Status.SOFT,
        )
        part = SparePart.objects.select_for_update().get(pk=reservation.spare_part_id)

        if part.quantity < reservation.quantity_reserved:
            raise ValueError(
                f"Stock for '{part.name}' dropped below reservation: "
                f"have {part.quantity}, reserved {reservation.quantity_reserved}."
            )

        part.quantity -= reservation.quantity_reserved
        part.save(update_fields=["quantity", "updated_at"])

        reservation.status = InventoryReservation.Status.HARD
        reservation.save(update_fields=["status"])

        # Check low stock alert
        if part.is_low_stock:
            InventoryService._send_low_stock_alert(part)

        logger.info(
            f"Hard deduction: {reservation.quantity_reserved}x {part.name} "
            f"(remaining: {part.quantity})"
        )

    @staticmethod
    @transaction.atomic
    def release_reservation(reservation_id: int):
        """Release a SOFT reservation (quote rejected/expired/cancelled)."""
        try:
            reservation = InventoryReservation.objects.select_for_update().get(
                pk=reservation_id,
                status=InventoryReservation.Status.SOFT,
            )
        except InventoryReservation.DoesNotExist:
            return

        reservation.status = InventoryReservation.Status.RELEASED
        reservation.save(update_fields=["status"])
        logger.info(f"Reservation #{reservation_id} released")

    @staticmethod
    def release_reservations_for_job(service_request):
        """Release all soft reservations for all quotes on a job."""
        from apps.provider.models import ServiceQuote
        quote_ids = ServiceQuote.objects.filter(
            job=service_request,
        ).values_list("pk", flat=True)

        released = InventoryReservation.objects.filter(
            quote_id__in=quote_ids,
            status=InventoryReservation.Status.SOFT,
        ).update(status=InventoryReservation.Status.RELEASED)

        if released:
            logger.info(
                f"Released {released} soft reservations for Job #{service_request.pk}"
            )

    @staticmethod
    def release_expired_reservations():
        """
        Release all soft reservations whose expiry has passed.
        Called by Celery beat task.
        """
        now = timezone.now()
        released = InventoryReservation.objects.filter(
            status=InventoryReservation.Status.SOFT,
            expires_at__isnull=False,
            expires_at__lt=now,
        ).update(status=InventoryReservation.Status.RELEASED)

        if released:
            logger.info(f"Released {released} expired soft reservations")
        return released

    @staticmethod
    def _send_low_stock_alert(part: SparePart):
        """Send notification to provider about low stock."""
        Notification.objects.create(
            user=part.provider,
            title="Low Stock Alert",
            message=(
                f"'{part.name}' is low on stock ({part.quantity} remaining). "
                f"Consider restocking."
            ),
            notification_type=Notification.Type.SYSTEM,
            related_object_id=part.pk,
            related_object_type="spare_part",
        )

    @staticmethod
    @transaction.atomic
    def restock_part(part_id: int, quantity: int, provider):
        """Add stock to a spare part."""
        part = SparePart.objects.select_for_update().get(
            pk=part_id, provider=provider,
        )
        part.quantity += quantity
        part.last_restocked_at = timezone.now()
        part.save(update_fields=["quantity", "last_restocked_at", "updated_at"])
        logger.info(f"Restocked {quantity}x {part.name} (new qty: {part.quantity})")
        return part
