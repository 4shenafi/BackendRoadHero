"""
Broadcast service — handles multi-provider job broadcasting via PostGIS.

When a driver creates an emergency request, the system broadcasts to
all verified, online providers within radius. Providers compete to accept.
"""

import logging

from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.utils import timezone

from apps.notifications.models import Notification
from apps.services.models import JobBroadcastOffer, ServiceRequest
from apps.users.models import ProviderProfile

logger = logging.getLogger(__name__)


class BroadcastService:
    """Handles finding and notifying nearby providers."""

    DEFAULT_RADIUS_KM = 10
    EXPANDED_RADIUS_KM = 20
    MAX_OFFERS = 5

    @staticmethod
    def find_and_notify_providers(job_id: int, radius_km: float = None):
        """
        Find nearby eligible providers and create broadcast offers.
        Called asynchronously by Celery task.
        """
        try:
            sr = ServiceRequest.objects.select_related("category").get(pk=job_id)
        except ServiceRequest.DoesNotExist:
            logger.warning(f"Job #{job_id} not found for broadcast")
            return 0

        if sr.status != ServiceRequest.Status.PENDING:
            logger.info(f"Job #{job_id} no longer pending, skipping broadcast")
            return 0

        if not sr.incident_location:
            logger.warning(f"Job #{job_id} has no location, cannot broadcast")
            return 0

        radius = radius_km or sr.broadcast_radius_km or BroadcastService.DEFAULT_RADIUS_KM
        point = sr.incident_location

        # Find eligible providers
        providers = ProviderProfile.objects.filter(
            verification_status=ProviderProfile.VerificationStatus.APPROVED,
            subscription_status__in=[
                ProviderProfile.SubscriptionStatus.ACTIVE,
                ProviderProfile.SubscriptionStatus.TRIAL,
            ],
            is_online=True,
            location__isnull=False,
            location__dwithin=(point, D(km=float(radius))),
        ).select_related("user")

        # Filter by category if specified
        if sr.category:
            providers = providers.filter(service_categories=sr.category)

        # Exclude providers who already received an offer for this job
        existing = JobBroadcastOffer.objects.filter(
            job=sr,
        ).values_list("provider_id", flat=True)
        providers = providers.exclude(user_id__in=existing)

        # Limit to top N by rating and distance
        providers = providers.order_by("-rating_avg")[:BroadcastService.MAX_OFFERS]

        offers_created = 0
        for profile in providers:
            JobBroadcastOffer.objects.create(
                job=sr,
                provider=profile.user,
            )
            offers_created += 1

            # Send push notification
            from apps.core.push_utils import create_and_push
            create_and_push(
                user=profile.user,
                title="New Job Request!",
                body=(
                    f"A driver needs {sr.category.name if sr.category else 'assistance'} "
                    f"nearby. Tap to accept."
                ),
                notif_type=Notification.Type.REQUEST,
                related_id=sr.pk,
                related_type="service_request",
            )

        logger.info(
            f"Job #{job_id}: broadcast to {offers_created} providers "
            f"within {radius}km"
        )
        return offers_created

    @staticmethod
    def expand_broadcast(job_id: int):
        """
        Called when initial broadcast expires without acceptance.
        Doubles the radius and re-broadcasts.
        """
        try:
            sr = ServiceRequest.objects.get(pk=job_id)
        except ServiceRequest.DoesNotExist:
            return 0

        if sr.status != ServiceRequest.Status.PENDING:
            return 0

        new_radius = float(sr.broadcast_radius_km or 10) * 2
        sr.broadcast_radius_km = min(new_radius, 50)  # Cap at 50km

        from datetime import timedelta
        sr.broadcast_expires_at = timezone.now() + timedelta(minutes=15)
        sr.save(update_fields=[
            "broadcast_radius_km", "broadcast_expires_at", "updated_at",
        ])

        return BroadcastService.find_and_notify_providers(
            job_id, radius_km=new_radius,
        )
