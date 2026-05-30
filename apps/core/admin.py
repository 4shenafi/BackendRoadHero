"""
Core app admin — System Audit Logs.

Registers Django's built-in LogEntry as a read-only admin view
accessible to superusers for tracking all admin actions.
"""

from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.utils.html import format_html


@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    """Read-only audit log for all admin actions."""

    list_display = ("action_time", "user_link", "action_flag_display", "content_type", "object_repr_short")
    list_filter = ("action_flag", "content_type", "user")
    search_fields = ("object_repr", "change_message", "user__full_name")
    date_hierarchy = "action_time"
    list_per_page = 50
    readonly_fields = (
        "action_time", "user", "content_type", "object_id",
        "object_repr", "action_flag", "change_message",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_module_permission(self, request):
        return request.user.is_superuser

    @admin.display(description="Admin User")
    def user_link(self, obj):
        if obj.user:
            return format_html(
                '<a href="/admin/users/user/{}/change/">{}</a>',
                obj.user_id, obj.user.full_name if hasattr(obj.user, "full_name") else str(obj.user),
            )
        return "—"

    @admin.display(description="Action")
    def action_flag_display(self, obj):
        flags = {1: ("➕ Add", "#28a745"), 2: ("✏️ Change", "#ffc107"), 3: ("🗑️ Delete", "#dc3545")}
        label, color = flags.get(obj.action_flag, ("?", "#ccc"))
        return format_html(
            '<span style="color:{};font-weight:600;">{}</span>',
            color, label,
        )

    @admin.display(description="Object")
    def object_repr_short(self, obj):
        r = obj.object_repr
        return r[:60] + "..." if len(r) > 60 else r
