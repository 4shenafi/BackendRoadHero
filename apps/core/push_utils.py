import logging

logger = logging.getLogger("apps.core.push")


def create_and_push(user, title, body, notif_type=None, related_id=None, related_type="", data_payload=None):
    """
    Create an in-app Notification.
    Note: FCM push notifications have been removed. Only in-app notifications are created.
    """
    from apps.notifications.models import Notification

    notif = Notification.objects.create(
        user=user,
        title=title,
        message=body,
        notification_type=notif_type or Notification.Type.SYSTEM,
        related_object_id=related_id,
        related_object_type=related_type,
    )

    logger.info(f"Created in-app notification for user {user.id}: {title}")
    return notif


def send_push_notification(user, title, body, data_payload=None):
    """
    FCM Push notifications are disabled. This function is kept for compatibility.
    """
    logger.warning("FCM push notifications are disabled.")
    return False


def broadcast_push_notification(tokens, title, body, data_payload=None):
    """
    FCM Push notifications are disabled. This function is kept for compatibility.
    """
    logger.warning("FCM multicast push notifications are disabled.")
    return None
