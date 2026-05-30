"""
Admin configuration for the notifications app.

Features:
- NotificationAdmin with enhanced list
- BroadcastNotification proxy model for admin-initiated broadcasts
"""

from django.contrib import admin, messages
from django.db.models import Q
from django.utils.html import format_html

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user_name", "title", "type_badge", "is_read", "created_at")
    list_filter = ("notification_type", "is_read")
    search_fields = ("user__full_name", "title", "message")
    raw_id_fields = ("user",)
    list_select_related = ("user",)
    list_per_page = 30
    readonly_fields = ("user", "title", "message", "notification_type", "is_read", "created_at")

    def has_add_permission(self, request):
        return False

    @admin.display(description="User", ordering="user__full_name")
    def user_name(self, obj):
        return obj.user.full_name

    @admin.display(description="Type")
    def type_badge(self, obj):
        colors = {
            "REQUEST": "#007bff",
            "APPOINTMENT": "#17a2b8",
            "SYSTEM": "#6c757d",
            "REMINDER": "#fd7e14",
            "VERIFICATION": "#28a745",
            "SUBSCRIPTION": "#6610f2",
        }
        bg = colors.get(obj.notification_type, "#ccc")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:.7rem;">{}</span>',
            bg, obj.get_notification_type_display(),
        )


# ═══════════════════════════════════════════════════════════════
# BROADCAST NOTIFICATION (Proxy model for admin-initiated broadcasts)
# ═══════════════════════════════════════════════════════════════

class BroadcastNotification(Notification):
    """Proxy model for admin broadcasting."""
    class Meta:
        proxy = True
        verbose_name = "Broadcast Notification"
        verbose_name_plural = "Broadcast Notifications"


@admin.register(BroadcastNotification)
class BroadcastNotificationAdmin(admin.ModelAdmin):
    """
    Admins create a broadcast here. On save, it creates individual
    Notification records for all matching users.
    """
    list_display = ("title", "notification_type", "created_at")
    list_filter = ("notification_type",)

    # Only show fields relevant for broadcasting
    fields = ("title", "message", "notification_type")

    def has_change_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        """Create notification records for all active users of the target role."""
        from apps.users.models import User

        # Determine target audience based on notification type
        if obj.notification_type == Notification.Type.SUBSCRIPTION:
            users = User.objects.filter(role=User.Role.SERVICE_PROVIDER, is_active=True)
        elif obj.notification_type == Notification.Type.REMINDER:
            users = User.objects.filter(role=User.Role.DRIVER, is_active=True)
        else:
            # SYSTEM broadcasts go to everyone
            users = User.objects.filter(is_active=True)

        # Bulk create notifications
        notifications = [
            Notification(
                user=user,
                title=obj.title,
                message=obj.message,
                notification_type=obj.notification_type,
            )
            for user in users
        ]
        created = Notification.objects.bulk_create(notifications)

        self.message_user(
            request,
            f"📢 Broadcast sent to {len(created)} user(s).",
            messages.SUCCESS,
        )
