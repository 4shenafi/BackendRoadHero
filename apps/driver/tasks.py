"""
Celery tasks for the Driver App.

CRON Jobs:
1. Vehicle Inspection Reminder — daily at 08:00 EAT
2. Auto-Cancel Stale Requests — every 5 minutes
"""

import logging
from datetime import timedelta
from dateutil.relativedelta import relativedelta

from celery import shared_task
from django.utils import timezone
from apps.core.push_utils import send_push_notification

logger = logging.getLogger(__name__)


@shared_task(name="driver.vehicle_inspection_reminder")
def vehicle_inspection_reminder():
    """
    Runs daily at 08:00 EAT.
    Finds vehicles where last_inspection_date is <= 11 months ago.
    Creates notification + push for each driver.
    """
    from apps.notifications.models import Notification
    from apps.users.models import Vehicle

    cutoff_date = timezone.now().date() - relativedelta(months=11)

    vehicles = Vehicle.objects.filter(
        last_inspection_date__isnull=False,
        last_inspection_date__lte=cutoff_date,
    ).select_related("owner", "make", "model")

    created_count = 0
    for vehicle in vehicles:
        make_name = vehicle.make.name if vehicle.make else "Your vehicle"
        model_name = vehicle.model.name if vehicle.model else ""
        vehicle_label = f"{make_name} {model_name}".strip()

        # Avoid duplicate reminders for the same vehicle on the same day
        today = timezone.now().date()
        already_notified = Notification.objects.filter(
            user=vehicle.owner,
            notification_type=Notification.Type.REMINDER,
            related_object_id=vehicle.id,
            related_object_type="vehicle",
            created_at__date=today,
        ).exists()

        if already_notified:
            continue

        Notification.objects.create(
            user=vehicle.owner,
            title="Vehicle Inspection Due",
            message=(
                f"Your {vehicle_label} inspection is due soon. "
                f"Book a verified garage today."
            ),
            notification_type=Notification.Type.REMINDER,
            related_object_id=vehicle.id,
            related_object_type="vehicle",
        )
        created_count += 1

        # Send FCM push notification
        send_push_notification(
            user=vehicle.owner,
            title="Vehicle Inspection Due",
            body=f"Your {vehicle_label} inspection is due soon. Book a verified garage today.",
            data_payload={
                "type": "INSPECTION_REMINDER",
                "vehicle_id": str(vehicle.id),
            }
        )

    logger.info(f"Vehicle inspection reminders sent: {created_count}")
    return created_count


@shared_task(name="driver.auto_cancel_stale_requests")
def auto_cancel_stale_requests():
    """
    Runs every 5 minutes.
    Auto-cancels requests stuck in PENDING for > 15 minutes.
    Notifies the driver.
    """
    from apps.notifications.models import Notification
    from apps.services.models import ServiceRequest

    threshold = timezone.now() - timedelta(minutes=15)

    stale_requests = ServiceRequest.objects.filter(
        status=ServiceRequest.Status.PENDING,
        created_at__lt=threshold,
    ).select_related("driver", "category")

    cancelled_count = 0
    for sr in stale_requests:
        sr.status = ServiceRequest.Status.CANCELLED
        sr.cancellation_reason = "Auto-cancelled: no response within 15 minutes."
        sr.cancelled_at = timezone.now()
        sr.save(update_fields=[
            "status", "cancellation_reason", "cancelled_at", "updated_at",
        ])

        # Notify driver
        cat_name = sr.category.name if sr.category else "Service"
        Notification.objects.create(
            user=sr.driver,
            title="Request Auto-Cancelled",
            message=(
                f"Your {cat_name} request was automatically cancelled "
                f"because no provider responded within 15 minutes."
            ),
            notification_type=Notification.Type.REQUEST,
            related_object_id=sr.id,
            related_object_type="service_request",
        )

        # Send push notification
        send_push_notification(
            user=sr.driver,
            title="Request Auto-Cancelled",
            body=f"Your {cat_name} request was cancelled due to timeout.",
            data_payload={
                "type": "REQUEST_AUTO_CANCELLED",
                "request_id": str(sr.id),
            }
        )
        cancelled_count += 1

    if cancelled_count:
        logger.info(f"Auto-cancelled {cancelled_count} stale requests")
    return cancelled_count
