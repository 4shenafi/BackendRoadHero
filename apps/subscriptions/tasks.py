"""
Celery tasks for the Subscriptions App.

CRON Jobs:
1. Subscription Expiry Warning — daily at 09:00 EAT
"""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.core.notification_utils import create_and_push
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


@shared_task(name="subscriptions.subscription_expiry_warning")
def subscription_expiry_warning():
    """
    Runs daily at 09:00 EAT.
    Notifies providers whose subscription expires within 3 days.
    """
    from apps.users.models import ProviderProfile

    warning_date = timezone.now() + timedelta(days=3)

    expiring_profiles = ProviderProfile.objects.filter(
        subscription_status=ProviderProfile.SubscriptionStatus.ACTIVE,
        subscription_end_date__isnull=False,
        subscription_end_date__lte=warning_date,
        subscription_end_date__gte=timezone.now(),
    ).select_related("user")

    notified = 0
    for profile in expiring_profiles:
        # Avoid duplicate warnings for the same day
        today = timezone.now().date()
        already_warned = Notification.objects.filter(
            user=profile.user,
            notification_type=Notification.Type.SUBSCRIPTION,
            created_at__date=today,
            title__icontains="expiring",
        ).exists()

        if already_warned:
            continue

        days_left = (profile.subscription_end_date - timezone.now()).days
        create_and_push(
            user=profile.user,
            title="Subscription Expiring Soon",
            body=f"Your subscription expires in {days_left} day{'s' if days_left != 1 else ''}. "
                 f"Renew now to stay visible to drivers.",
            notif_type=Notification.Type.SUBSCRIPTION,
            related_id=profile.id,
            related_type="provider_profile",
        )
        notified += 1

    logger.info(f"Subscription expiry warnings sent: {notified}")
    return notified


@shared_task(name="subscriptions.deactivate_expired_subscriptions")
def deactivate_expired_subscriptions():
    """
    Runs daily at 00:30 EAT.
    Marks ACTIVE/TRIAL subscriptions as EXPIRED when their end date has passed.
    """
    from apps.users.models import ProviderProfile

    now = timezone.now()
    expired_profiles = ProviderProfile.objects.filter(
        subscription_status__in=[
            ProviderProfile.SubscriptionStatus.ACTIVE,
            ProviderProfile.SubscriptionStatus.TRIAL,
        ],
        subscription_end_date__isnull=False,
        subscription_end_date__lt=now,
    )

    count = expired_profiles.update(
        subscription_status=ProviderProfile.SubscriptionStatus.EXPIRED,
        is_online=False,
    )

    logger.info(f"Deactivated {count} expired subscriptions")
    return count
