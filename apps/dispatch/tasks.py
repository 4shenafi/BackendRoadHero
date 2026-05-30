"""
Celery tasks for the dispatch engine.
Implements automated provider matching via PostGIS.
"""

from celery import shared_task
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.services.models import ServiceRequest
from apps.users.models import User, ProviderProfile
from apps.notifications.models import Notification
from apps.core.push_utils import send_push_notification, broadcast_push_notification


@shared_task(bind=True, max_retries=3)
def find_nearby_providers(self, request_id, radius_km=5.0):
    """
    Find available providers within radius using PostGIS DWithin queries.
    Triggered when a new ServiceRequest is created without a specific provider.
    """
    try:
        sr = ServiceRequest.objects.get(id=request_id)
    except ServiceRequest.DoesNotExist:
        return

    # Only dispatch if still pending and no provider claimed it
    if sr.status != ServiceRequest.Status.PENDING or sr.provider is not None:
        return

    if not sr.incident_location:
        return

    # Find online providers within radius
    # Convert km to degrees (approx 1° ≈ 111.32 km) for SRID 4326
    radius_deg = radius_km / 111.32
    providers = ProviderProfile.objects.filter(
        is_online=True,
        verification_status=ProviderProfile.VerificationStatus.APPROVED,
        location__isnull=False,
        location__dwithin=(sr.incident_location, radius_deg),
    )

    # Filter by required service category
    if sr.category_id:
        providers = providers.filter(service_categories__id=sr.category_id)

    provider_ids = list(providers.values_list('user_id', flat=True))

    if provider_ids:
        # We found providers! Notify them.
        notify_providers.delay(request_id, provider_ids)
    
    # Schedule expansion in 2 minutes
    expand_search_radius.apply_async((request_id, radius_km), countdown=120)


@shared_task(bind=True, max_retries=3)
def notify_providers(self, request_id, provider_ids):
    """
    Send notifications to matched providers about a new request.
    Includes persistent DB notifications and real-time WebSockets.
    """
    try:
        sr = ServiceRequest.objects.get(id=request_id)
    except ServiceRequest.DoesNotExist:
        return

    if sr.status != ServiceRequest.Status.PENDING:
        return

    # Create persistent notifications
    notifications = []
    category_name = sr.category.name if sr.category else "General"
    title = f"New {category_name} Request Nearby"
    message = "A driver has requested assistance in your coverage area. Accept it now before someone else does!"

    for provider_id in provider_ids:
        notifications.append(
            Notification(
                user_id=provider_id,
                title=title,
                message=message,
                notification_type=Notification.Type.REQUEST,
                related_object_id=sr.id,
                related_object_type="ServiceRequest"
            )
        )
    Notification.objects.bulk_create(notifications, ignore_conflicts=True)

    # Broadcast via WebSockets
    channel_layer = get_channel_layer()
    if channel_layer:
        for provider_id in provider_ids:
            # We assume providers listen to their own user-specific groups
            # Setup during connection: f"user_{provider_id}"
            async_to_sync(channel_layer.group_send)(
                f"user_{provider_id}",
                {
                    "type": "dispatch_event",
                    "event_type": "new_job_available",
                    "request_id": sr.id,
                    "title": title,
                }
            )
    
    # Send FCM Push Notifications (Broadcast to all matched providers)
    matched_users = User.objects.filter(id__in=provider_ids, push_notifications=True)
    tokens = [u.device_token for u in matched_users if u.device_token]
    if tokens:
        broadcast_push_notification(
            tokens=tokens,
            title=title,
            body=message,
            data_payload={
                "type": "NEW_JOB",
                "request_id": str(sr.id),
            }
        )


@shared_task(bind=True)
def expand_search_radius(self, request_id, current_radius_km):
    """
    Expand search radius if no provider accepts within timeout.
    Called after 2 minutes of waiting.
    """
    try:
        sr = ServiceRequest.objects.get(id=request_id)
    except ServiceRequest.DoesNotExist:
        return

    # If it's already accepted, cancelled, etc., or claimed by a provider, stop.
    if sr.status != ServiceRequest.Status.PENDING or sr.provider is not None:
        return

    MAX_RADIUS = 20.0  # Cap search at 20km
    next_radius = current_radius_km + 5.0

    if next_radius <= MAX_RADIUS:
        # Run another search with the wider radius
        find_nearby_providers.delay(request_id, radius_km=next_radius)
    else:
        # Time out the request since no one is available in the massive radius
        sr.status = ServiceRequest.Status.CANCELLED
        sr.cancellation_reason = "No providers available in your area."
        sr.save(update_fields=["status", "cancellation_reason"])

        # Notify the driver that we couldn't find anyone
        Notification.objects.create(
            user=sr.driver,
            title="Request Cancelled",
            message="We're sorry, but no providers are currently available in your area. Please try again later.",
            notification_type=Notification.Type.REQUEST,
            related_object_id=sr.id,
            related_object_type="ServiceRequest"
        )
        
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"user_{sr.driver.id}",
                {
                    "type": "dispatch_event",
                    "event_type": "request_timeout",
                    "request_id": sr.id,
                }
            )
        
        # Send FCM Push to driver
        send_push_notification(
            user=sr.driver,
            title="Request Cancelled",
            body="No providers are currently available in your area.",
            data_payload={
                "type": "REQUEST_TIMED_OUT",
                "request_id": str(sr.id),
            }
        )
