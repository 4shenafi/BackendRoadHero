"""
Central notification helper — creates in-app notification.
Note: FCM push notifications have been removed.

Usage:
    from apps.core.notification_utils import create_and_push
    create_and_push(
        user=driver,
        title="Job Accepted",
        body="Your towing request has been accepted.",
        notif_type=Notification.Type.JOB_UPDATE,
        related_id=service_request.id,
        related_type="service_request",
    )
"""

import logging
from apps.notifications.models import Notification
from apps.core.push_utils import create_and_push as _create_and_push

logger = logging.getLogger(__name__)


def create_and_push(
    user,
    title,
    body,
    notif_type=Notification.Type.SYSTEM,
    related_id=None,
    related_type="",
    data_payload=None,
):
    """
    Create an in-app notification record.
    Note: FCM push notifications have been removed.

    Args:
        user: The recipient User instance.
        title: Notification title.
        body: Notification body/message.
        notif_type: Notification.Type enum value.
        related_id: Optional PK of the related object.
        related_type: Optional string label (e.g. "service_request", "review").
        data_payload: Optional dict of extra data (stored but not pushed).

    Returns:
        The created Notification instance.
    """
    return _create_and_push(
        user=user,
        title=title,
        body=body,
        notif_type=notif_type,
        related_id=related_id,
        related_type=related_type,
        data_payload=data_payload,
    )
