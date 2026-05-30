"""
Admin configuration for the provider app.

Features:
- TechnicianAdmin with specialties display
- RevenueTransactionAdmin with date hierarchy and import/export
- ChatMessageAdmin read-only
"""

from django.contrib import admin
from django.utils.html import format_html
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from .models import Technician, ProviderService, RevenueTransaction, ChatMessage


# ═══════════════════════════════════════════════════════════════
# RESOURCES
# ═══════════════════════════════════════════════════════════════

class RevenueResource(resources.ModelResource):
    class Meta:
        model = RevenueTransaction
        fields = (
            "id", "provider__full_name", "amount", "payment_method",
            "type", "service_provided", "date",
        )
        export_order = fields


# ═══════════════════════════════════════════════════════════════
# TECHNICIAN
# ═══════════════════════════════════════════════════════════════

@admin.register(Technician)
class TechnicianAdmin(admin.ModelAdmin):
    list_display = ("full_name", "provider_name", "phone_number", "specialties_display", "rating", "is_active")
    list_filter = ("is_active",)
    search_fields = ("full_name", "phone_number", "provider__full_name")
    raw_id_fields = ("provider",)
    list_select_related = ("provider",)

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Specialties")
    def specialties_display(self, obj):
        if obj.specialties:
            badges = "".join(
                f'<span style="background:#e8f4fd;color:#1a5276;padding:1px 8px;border-radius:10px;'
                f'font-size:.7rem;margin-right:4px;">{s}</span>'
                for s in obj.specialties[:4]
            )
            return format_html(badges)
        return "—"


# ═══════════════════════════════════════════════════════════════
# PROVIDER SERVICE
# ═══════════════════════════════════════════════════════════════

@admin.register(ProviderService)
class ProviderServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "provider_name", "price_display", "is_visible", "is_custom")
    list_filter = ("is_visible", "is_custom")
    search_fields = ("name", "provider__full_name")
    raw_id_fields = ("provider", "category")
    list_select_related = ("provider", "category")

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Price (ETB)")
    def price_display(self, obj):
        if obj.base_price:
            return f"{obj.base_price:,.2f}"
        return "Contact"


# ═══════════════════════════════════════════════════════════════
# REVENUE
# ═══════════════════════════════════════════════════════════════

@admin.register(RevenueTransaction)
class RevenueTransactionAdmin(ImportExportModelAdmin):
    resource_class = RevenueResource

    list_display = ("provider_name", "amount_display", "payment_method", "type_badge", "service_provided", "date")
    list_filter = ("type", "payment_method")
    search_fields = ("provider__full_name", "service_provided")
    raw_id_fields = ("provider", "job", "technician")
    list_select_related = ("provider", "job", "technician")
    date_hierarchy = "date"
    list_per_page = 30

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Amount (ETB)")
    def amount_display(self, obj):
        return f"{obj.amount:,.2f}"

    @admin.display(description="Type")
    def type_badge(self, obj):
        if obj.type == "APP":
            return format_html(
                '<span style="background:#28a745;color:#fff;padding:2px 8px;border-radius:10px;font-size:.7rem;">App</span>'
            )
        return format_html(
            '<span style="background:#17a2b8;color:#fff;padding:2px 8px;border-radius:10px;font-size:.7rem;">Walk-in</span>'
        )


# ═══════════════════════════════════════════════════════════════
# CHAT MESSAGE
# ═══════════════════════════════════════════════════════════════

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("job", "sender_name", "content_preview", "created_at")
    search_fields = ("content", "sender__full_name")
    raw_id_fields = ("job", "sender")
    list_select_related = ("job", "sender")
    readonly_fields = ("job", "sender", "content", "created_at")

    def has_add_permission(self, request):
        return False

    @admin.display(description="Sender", ordering="sender__full_name")
    def sender_name(self, obj):
        return obj.sender.full_name

    @admin.display(description="Message")
    def content_preview(self, obj):
        return obj.content[:80] + "..." if len(obj.content) > 80 else obj.content


# ═══════════════════════════════════════════════════════════════
# SUPPORT THREADS
# ═══════════════════════════════════════════════════════════════

from .models import SupportThread, SupportMessage


@admin.register(SupportThread)
class SupportThreadAdmin(admin.ModelAdmin):
    list_display = ("id", "thread_type", "status", "initiator_name", "participant_name", "subject_preview", "created_at")
    list_filter = ("thread_type", "status")
    search_fields = ("subject", "initiator__full_name", "participant__full_name")
    raw_id_fields = ("initiator", "participant", "related_job")
    list_select_related = ("initiator", "participant")
    list_per_page = 30

    @admin.display(description="Initiator", ordering="initiator__full_name")
    def initiator_name(self, obj):
        return obj.initiator.full_name

    @admin.display(description="Participant", ordering="participant__full_name")
    def participant_name(self, obj):
        return obj.participant.full_name

    @admin.display(description="Subject")
    def subject_preview(self, obj):
        return obj.subject[:60] if obj.subject else "—"


@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ("thread", "sender_name", "content_preview", "created_at")
    search_fields = ("content", "sender__full_name")
    raw_id_fields = ("thread", "sender")
    list_select_related = ("thread", "sender")

    @admin.display(description="Sender", ordering="sender__full_name")
    def sender_name(self, obj):
        return obj.sender.full_name

    @admin.display(description="Message")
    def content_preview(self, obj):
        return obj.content[:80] + "..." if len(obj.content) > 80 else obj.content

