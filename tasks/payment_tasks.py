"""
Celery tasks for payment reconciliation and provider payouts.

Tasks:
- expire_pending_quotes: Expire quotes past their deadline
- reconcile_pending_payments: Check for stuck payments
- generate_weekly_provider_reports: Weekly earnings summary
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="payments.expire_pending_quotes")
def expire_pending_quotes():
    """
    Runs every 5 minutes.
    Expires SENT quotes that have passed their expires_at timestamp.
    Releases associated soft inventory reservations.
    """
    from django.utils import timezone

    from apps.provider.models import ServiceQuote
    from services.quote_engine import QuoteEngine

    now = timezone.now()
    expired_quotes = ServiceQuote.objects.filter(
        status=ServiceQuote.Status.SENT,
        expires_at__isnull=False,
        expires_at__lt=now,
    )

    count = 0
    for quote in expired_quotes:
        result = QuoteEngine.expire_quote(quote.pk)
        if result.success:
            count += 1

    if count:
        logger.info(f"Expired {count} pending quotes")
    return count


@shared_task(name="payments.reconcile_pending_payments")
def reconcile_pending_payments():
    """
    Runs every 30 minutes.
    Checks for payments stuck in PENDING/HOLD state for > 24 hours.
    Verifies with Chapa API and updates status accordingly.
    """
    from datetime import timedelta

    from django.utils import timezone

    from apps.services.models import DriverPayment

    threshold = timezone.now() - timedelta(hours=24)

    stuck_payments = DriverPayment.objects.filter(
        status__in=[DriverPayment.Status.PENDING, DriverPayment.Status.HOLD],
        created_at__lt=threshold,
        chapa_tx_ref__isnull=False,
    )

    reconciled = 0
    for payment in stuck_payments:
        try:
            from apps.core.chapa_utils import verify_payment
            result = verify_payment(payment.chapa_tx_ref)

            if result and result.get("status") == "success":
                payment.status = DriverPayment.Status.HOLD
                payment.held_at = timezone.now()
                payment.chapa_response = result
                payment.save(update_fields=[
                    "status", "held_at", "chapa_response", "updated_at",
                ])
                reconciled += 1
                logger.info(f"Reconciled payment #{payment.pk} as successful")
            elif result and result.get("status") == "failed":
                payment.status = DriverPayment.Status.FAILED
                payment.chapa_response = result
                payment.save(update_fields=["status", "chapa_response", "updated_at"])
                reconciled += 1
                logger.info(f"Reconciled payment #{payment.pk} as failed")
        except Exception as e:
            logger.error(f"Failed to reconcile payment #{payment.pk}: {e}")

    if reconciled:
        logger.info(f"Reconciled {reconciled} stuck payments")
    return reconciled


@shared_task(name="payments.generate_weekly_provider_reports")
def generate_weekly_provider_reports():
    """
    Runs weekly (Sunday midnight).
    Generates earnings summary for each active provider.
    Sends notification with weekly stats.
    """
    from datetime import timedelta

    from django.db.models import Count, Sum
    from django.utils import timezone

    from apps.notifications.models import Notification
    from apps.services.models import DriverPayment, ServiceRequest
    from apps.users.models import ProviderProfile

    now = timezone.now()
    week_start = now - timedelta(days=7)

    active_providers = ProviderProfile.objects.filter(
        subscription_status__in=[
            ProviderProfile.SubscriptionStatus.ACTIVE,
            ProviderProfile.SubscriptionStatus.TRIAL,
        ],
    ).select_related("user")

    report_count = 0
    for profile in active_providers:
        user = profile.user

        # Jobs completed this week
        jobs = ServiceRequest.objects.filter(
            provider=user,
            status=ServiceRequest.Status.COMPLETED,
            completed_at__gte=week_start,
            completed_at__lt=now,
        ).aggregate(
            count=Count("id"),
        )

        # Earnings this week
        earnings = DriverPayment.objects.filter(
            provider=user,
            status__in=[
                DriverPayment.Status.RELEASED,
                DriverPayment.Status.COMPLETED,
            ],
            released_at__gte=week_start,
            released_at__lt=now,
        ).aggregate(
            total=Sum("provider_payout"),
            commission=Sum("commission_amount"),
        )

        total_earnings = earnings["total"] or 0
        total_commission = earnings["commission"] or 0
        job_count = jobs["count"] or 0

        if job_count == 0 and total_earnings == 0:
            continue

        Notification.objects.create(
            user=user,
            title="Weekly Earnings Report",
            message=(
                f"This week: {job_count} jobs completed, "
                f"{total_earnings} ETB earned "
                f"(commission: {total_commission} ETB)."
            ),
            notification_type=Notification.Type.SYSTEM,
            related_object_type="weekly_report",
        )

        report_count += 1

    logger.info(f"Generated {report_count} weekly provider reports")
    return report_count


@shared_task(name="payments.release_expired_reservations")
def release_expired_reservations():
    """
    Runs every 10 minutes.
    Releases soft inventory reservations that have expired.
    """
    from services.inventory_service import InventoryService
    return InventoryService.release_expired_reservations()
