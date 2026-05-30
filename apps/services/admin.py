"""
Admin configuration for the services app.

Features:
- ServiceRequestAdmin: Read-only, color-coded status badges, Google Maps links
- ServiceCategoryAdmin: With icon preview
- ReviewAdmin: Enhanced star display
"""

from django.contrib import admin
from django.utils.html import format_html
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from .models import (
    ServiceCategory,
    ServiceRequest,
    Appointment,
    Review,
    FavoriteProvider,
    CommonIssuePrice,
    DriverPayment,
)


# ═══════════════════════════════════════════════════════════════
# SERVICE CATEGORY
# ═══════════════════════════════════════════════════════════════

@admin.register(ServiceCategory)
class ServiceCategoryAdmin(ImportExportModelAdmin):
    list_display = ("name", "icon_preview", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)

    @admin.display(description="Icon")
    def icon_preview(self, obj):
        if obj.icon:
            return format_html('<img src="{}" style="width:28px;height:28px;border-radius:4px;">', obj.icon.url)
        return "—"


# ═══════════════════════════════════════════════════════════════
# SERVICE REQUEST (Read-only, core monitoring)
# ═══════════════════════════════════════════════════════════════

class ServiceRequestResource(resources.ModelResource):
    class Meta:
        model = ServiceRequest
        fields = (
            "id", "driver__full_name", "provider__full_name",
            "category__name", "status", "description",
            "total_cost", "created_at", "completed_at",
        )
        export_order = fields


@admin.register(ServiceRequest)
class ServiceRequestAdmin(ImportExportModelAdmin):
    resource_class = ServiceRequestResource

    list_display = (
        "id", "driver_name", "provider_name", "category",
        "status_badge", "cost_display", "is_scheduled", "created_at",
    )
    list_filter = ("status", "is_scheduled", "category")
    search_fields = ("driver__full_name", "provider__full_name", "description", "id")
    raw_id_fields = ("driver", "provider", "category", "vehicle", "technician")
    readonly_fields = (
        "created_at", "updated_at", "idempotency_key",
        "accepted_at", "completed_at", "google_maps_link",
    )
    date_hierarchy = "created_at"
    list_per_page = 30

    fieldsets = (
        ("Request", {
            "fields": (
                "driver", "provider", "category", "vehicle", "status",
                "description", "is_scheduled", "scheduled_time",
            ),
        }),
        ("Location", {
            "fields": ("google_maps_link", "driver_address"),
        }),
        ("Financial", {
            "fields": ("total_cost", "payment_method"),
        }),
        ("Job Details", {
            "fields": ("technician", "eta_minutes", "cancellation_reason"),
        }),
        ("Timestamps", {
            "fields": ("created_at", "accepted_at", "completed_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    def has_add_permission(self, request):
        return False

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .select_related("driver", "provider", "category", "vehicle", "technician")
        )

    @admin.display(description="Driver", ordering="driver__full_name")
    def driver_name(self, obj):
        return obj.driver.full_name if obj.driver else "—"

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name if obj.provider else "—"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "PENDING": "#ffc107",
            "ACCEPTED": "#17a2b8",
            "EN_ROUTE": "#007bff",
            "ARRIVED": "#6610f2",
            "IN_PROGRESS": "#fd7e14",
            "ON_THE_WAY": "#007bff",
            "COMPLETED": "#28a745",
            "CANCELLED": "#dc3545",
            "REJECTED": "#6c757d",
        }
        fg = "#fff" if obj.status not in ("PENDING",) else "#000"
        bg = colors.get(obj.status, "#ccc")
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:12px;font-size:.75rem;font-weight:600;">{}</span>',
            bg, fg, obj.get_status_display(),
        )

    @admin.display(description="Cost (ETB)")
    def cost_display(self, obj):
        if obj.total_cost:
            return f"{obj.total_cost:,.2f}"
        return "—"

    @admin.display(description="📍 Map")
    def google_maps_link(self, obj):
        if obj.driver_lat and obj.driver_lng:
            url = f"https://www.google.com/maps?q={obj.driver_lat},{obj.driver_lng}"
            return format_html(
                '<a href="{}" target="_blank" style="color:#2980b9;">'
                '<i class="fas fa-map-marker-alt"></i> View on Google Maps '
                '({}, {})</a>',
                url, obj.driver_lat, obj.driver_lng,
            )
        return "No location data"


# ═══════════════════════════════════════════════════════════════
# REMAINING MODELS
# ═══════════════════════════════════════════════════════════════

@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("id", "driver", "garage", "service_type", "scheduled_date", "status")
    list_filter = ("status",)
    search_fields = ("driver__full_name", "garage__full_name")
    raw_id_fields = ("driver", "garage")
    list_select_related = ("driver", "garage")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "driver_name", "provider_name", "star_rating", "has_reply", "created_at")
    list_filter = ("rating",)
    search_fields = ("driver__full_name", "provider__full_name", "comment")
    raw_id_fields = ("service_request", "driver", "provider")
    list_select_related = ("driver", "provider", "service_request")
    readonly_fields = ("service_request", "driver", "provider", "rating", "tags", "comment", "created_at")

    @admin.display(description="Driver", ordering="driver__full_name")
    def driver_name(self, obj):
        return obj.driver.full_name

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Rating")
    def star_rating(self, obj):
        stars = "★" * obj.rating + "☆" * (5 - obj.rating)
        return format_html('<span style="color:#f39c12;font-size:1rem;">{}</span>', stars)

    @admin.display(description="Reply?", boolean=True)
    def has_reply(self, obj):
        return bool(obj.reply)


@admin.register(FavoriteProvider)
class FavoriteProviderAdmin(admin.ModelAdmin):
    list_display = ("driver", "provider", "order")
    raw_id_fields = ("driver", "provider")
    list_select_related = ("driver", "provider")


@admin.register(CommonIssuePrice)
class CommonIssuePriceAdmin(admin.ModelAdmin):
    list_display = ("provider", "issue_name", "price_display")
    search_fields = ("issue_name", "provider__full_name")
    raw_id_fields = ("provider",)
    list_select_related = ("provider",)

    @admin.display(description="Price (ETB)")
    def price_display(self, obj):
        return f"{obj.price:,.2f}"


# ═══════════════════════════════════════════════════════════════
# DRIVER PAYMENT
# ═══════════════════════════════════════════════════════════════

@admin.register(DriverPayment)
class DriverPaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "driver_name", "provider_name", "amount_display", "method", "status_badge", "created_at")
    list_filter = ("method", "status")
    search_fields = ("driver__full_name", "provider__full_name", "chapa_tx_ref")
    raw_id_fields = ("service_request", "driver", "provider")
    list_select_related = ("driver", "provider", "service_request")
    list_per_page = 30

    @admin.display(description="Driver", ordering="driver__full_name")
    def driver_name(self, obj):
        return obj.driver.full_name

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name if obj.provider else "—"

    @admin.display(description="Amount (ETB)")
    def amount_display(self, obj):
        return f"{obj.amount:,.2f}"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {"PENDING": "#ffc107", "COMPLETED": "#28a745", "FAILED": "#dc3545", "REFUNDED": "#6c757d"}
        bg = colors.get(obj.status, "#ccc")
        fg = "#000" if obj.status == "PENDING" else "#fff"
        return format_html(
            '<span style="background:{};color:{};padding:2px 8px;border-radius:10px;font-size:.7rem;">{}</span>',
            bg, fg, obj.status,
        )

