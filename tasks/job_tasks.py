"""
Celery tasks for job lifecycle and broadcast management.

Tasks:
- broadcast_to_providers: Send job offers to nearby providers
- expire_unanswered_broadcasts: Auto-expire stale broadcasts
- send_appointment_reminders: Remind about upcoming scheduled jobs
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="jobs.broadcast_to_providers")
def broadcast_to_providers(job_id: int, radius_km: float = 10.0):
    """
    Find nearby providers and send them broadcast offers.
    Fired when a new service request is created.
    """
    from services.broadcast_service import BroadcastService

    count = BroadcastService.find_and_notify_providers(job_id, radius_km)
    logger.info(f"Broadcast task: sent {count} offers for Job #{job_id}")
    return count


@shared_task(name="jobs.expire_unanswered_broadcasts")
def expire_unanswered_broadcasts():
    """
    Runs every 5 minutes.
    Expires broadcast offers that haven't been responded to.
    Optionally expands the radius for emergency jobs still waiting.
    """
    from django.utils import timezone

    from apps.services.models import JobBroadcastOffer, ServiceRequest

    now = timezone.now()

    # Expire individual offers older than 10 minutes
    from datetime import timedelta
    offer_threshold = now - timedelta(minutes=10)

    expired_offers = JobBroadcastOffer.objects.filter(
        response=JobBroadcastOffer.Response.PENDING,
        offered_at__lt=offer_threshold,
    ).update(
        response=JobBroadcastOffer.Response.EXPIRED,
        responded_at=now,
    )

    if expired_offers:
        logger.info(f"Expired {expired_offers} unanswered broadcast offers")

    # Expand radius for jobs whose broadcast has expired but are still pending
    stale_jobs = ServiceRequest.objects.filter(
        status=ServiceRequest.Status.PENDING,
        request_stage=ServiceRequest.RequestStage.BROADCAST,
        broadcast_expires_at__isnull=False,
        broadcast_expires_at__lt=now,
        is_emergency=True,
    )

    from services.broadcast_service import BroadcastService

    expanded = 0
    for sr in stale_jobs:
        count = BroadcastService.expand_broadcast(sr.pk)
        if count > 0:
            expanded += 1

    if expanded:
        logger.info(f"Expanded broadcast radius for {expanded} stale emergency jobs")

    return {"expired_offers": expired_offers, "expanded_broadcasts": expanded}


@shared_task(name="jobs.send_appointment_reminders")
def send_appointment_reminders():
    """
    Runs hourly.
    Sends reminders for scheduled jobs happening in the next 2 hours.
    """
    from datetime import timedelta

    from django.utils import timezone

    from apps.core.push_utils import send_push_notification
    from apps.notifications.models import Notification
    from apps.services.models import ServiceRequest

    now = timezone.now()
    window_start = now + timedelta(hours=1, minutes=30)
    window_end = now + timedelta(hours=2, minutes=30)

    upcoming = ServiceRequest.objects.filter(
        is_scheduled=True,
        scheduled_time__gte=window_start,
        scheduled_time__lt=window_end,
        status__in=[ServiceRequest.Status.PENDING, ServiceRequest.Status.ACCEPTED],
    ).select_related("driver", "provider", "category")

    reminded = 0
    for sr in upcoming:
        # Avoid duplicate reminders
        already = Notification.objects.filter(
            user=sr.driver,
            notification_type=Notification.Type.REMINDER,
            related_object_id=sr.pk,
            related_object_type="service_request_reminder",
            created_at__date=now.date(),
        ).exists()

        if already:
            continue

        cat = sr.category.name if sr.category else "Service"
        time_str = sr.scheduled_time.strftime("%H:%M")

        Notification.objects.create(
            user=sr.driver,
            title="Appointment Reminder",
            message=f"Your {cat} appointment is at {time_str} today.",
            notification_type=Notification.Type.REMINDER,
            related_object_id=sr.pk,
            related_object_type="service_request_reminder",
        )

        send_push_notification(
            user=sr.driver,
            title="Appointment Reminder",
            body=f"Your {cat} appointment is at {time_str} today.",
            data_payload={
                "type": "APPOINTMENT_REMINDER",
                "request_id": str(sr.pk),
            },
        )

        # Also remind the provider
        if sr.provider:
            Notification.objects.create(
                user=sr.provider,
                title="Upcoming Appointment",
                message=f"You have a {cat} appointment at {time_str} today.",
                notification_type=Notification.Type.REMINDER,
                related_object_id=sr.pk,
                related_object_type="service_request_reminder",
            )

        reminded += 1

    if reminded:
        logger.info(f"Sent {reminded} appointment reminders")
    return reminded
