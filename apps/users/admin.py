"""
Admin configuration for the users app.

Features:
- UserAdmin with role badges, vehicle inlines, suspend/activate actions
- ProviderProfileAdmin with document preview, approve/reject workflow, provider inlines
- CarMakeAdmin with VehicleModel TabularInline
- Import/Export on key models
"""

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from datetime import timedelta
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from apps.inventory.models import SparePart
from apps.provider.models import Technician, ProviderService

from .models import (
    User, CarMake, VehicleModel, Vehicle,
    DriverProfile, ProviderProfile, OTPCode,
)


# ═══════════════════════════════════════════════════════════════
# IMPORT / EXPORT RESOURCES
# ═══════════════════════════════════════════════════════════════

class UserResource(resources.ModelResource):
    class Meta:
        model = User
        fields = ("id", "phone_number", "full_name", "email", "role", "is_verified", "is_active", "created_at")
        export_order = fields


class ProviderProfileResource(resources.ModelResource):
    class Meta:
        model = ProviderProfile
        fields = (
            "id", "user__full_name", "user__phone_number", "business_name",
            "verification_status", "subscription_status", "rating_avg", "rating_count",
            "is_online", "created_at",
        )
        export_order = fields


# ═══════════════════════════════════════════════════════════════
# INLINES
# ═══════════════════════════════════════════════════════════════

class VehicleInline(admin.TabularInline):
    """Show driver's vehicles inline on User detail."""
    model = Vehicle
    extra = 0
    readonly_fields = ("make", "model", "year", "plate_number", "last_inspection_date")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class VehicleModelInline(admin.TabularInline):
    """Manage vehicle models inside CarMake page."""
    model = VehicleModel
    extra = 1
    fields = ("name",)


# Inlines moved to custom HTML tables inside ProviderProfileAdmin due to FK schema linking to User instead of ProviderProfile.


# ═══════════════════════════════════════════════════════════════
# USER ADMIN
# ═══════════════════════════════════════════════════════════════

@admin.register(User)
class UserAdmin(ImportExportModelAdmin, BaseUserAdmin):
    resource_class = UserResource

    list_display = (
        "phone_number", "full_name", "role_badge", "is_verified",
        "is_active", "total_requests", "created_at",
    )
    list_display_links = ("phone_number", "full_name")
    list_filter = ("role", "is_verified", "is_active", "language")
    search_fields = ("phone_number", "full_name", "email")
    ordering = ("-created_at",)
    list_per_page = 30

    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        ("Personal Info", {"fields": ("full_name", "email", "profile_picture_url", "role", "language")}),
        ("Push Notifications", {"fields": ("device_token", "push_notifications")}),
        ("Status", {"fields": ("is_verified", "is_active", "is_staff", "is_superuser")}),
        ("Permissions", {"fields": ("groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("phone_number", "full_name", "role", "password1", "password2"),
        }),
    )

    actions = ["suspend_users", "activate_users"]

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(_total_requests=Count("service_requests_as_driver"))
        )

    def get_inlines(self, request, obj=None):
        if obj and obj.is_driver:
            return [VehicleInline]
        return []

    @admin.display(description="Role", ordering="role")
    def role_badge(self, obj):
        colors = {
            "DRIVER": "#27ae60",
            "SERVICE_PROVIDER": "#2980b9",
            "ADMIN": "#8e44ad",
        }
        color = colors.get(obj.role, "#7f8c8d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 10px;border-radius:12px;font-size:.75rem;font-weight:600;">{}</span>',
            color, obj.get_role_display(),
        )

    @admin.display(description="Requests", ordering="_total_requests")
    def total_requests(self, obj):
        return obj._total_requests

    @admin.action(description="🔒 Suspend selected users")
    def suspend_users(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} user(s) suspended.", messages.WARNING)

    @admin.action(description="✅ Activate selected users")
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user(s) activated.", messages.SUCCESS)


# ═══════════════════════════════════════════════════════════════
# PROVIDER PROFILE ADMIN (Critical Verification Workflow)
# ═══════════════════════════════════════════════════════════════

@admin.register(ProviderProfile)
class ProviderProfileAdmin(ImportExportModelAdmin):
    resource_class = ProviderProfileResource

    list_display = (
        "business_name", "owner_name", "owner_phone", "area",
        "verification_badge", "subscription_badge",
        "rating_avg", "is_online",
    )
    list_filter = ("verification_status", "subscription_status", "is_online", "service_categories")
    search_fields = ("business_name", "user__full_name", "user__phone_number", "address")
    raw_id_fields = ("user",)
    filter_horizontal = ("service_categories",)
    list_per_page = 25

    readonly_fields = (
        "owner_name", "owner_phone", "rating_avg", "rating_count",
        "document_preview", "created_at", "updated_at",
        "technicians_table", "services_table", "parts_table",
    )

    fieldsets = (
        ("Provider", {
            "fields": ("user", "business_name", "owner_name", "owner_phone"),
        }),
        ("Verification", {
            "fields": ("verification_status", "rejection_reason", "document_preview"),
        }),
        ("Services & Location", {
            "fields": ("service_categories", "address", "coverage_radius_km", "is_online"),
        }),
        ("Inventory & Team", {
            "fields": ("technicians_table", "services_table", "parts_table"),
            "classes": ("collapse",),
        }),
        ("Subscription", {
            "fields": ("subscription_status", "subscription_end_date", "trial_start_date"),
        }),
        ("Ratings", {
            "fields": ("rating_avg", "rating_count"),
        }),
        ("Documents (URLs)", {
            "fields": ("business_license_url", "tin_certificate_url", "owner_id_url", "tin_number"),
            "classes": ("collapse",),
        }),
        ("Public Profile", {
            "fields": ("public_phone", "facebook_url", "telegram_channel", "address_instructions", "gallery_urls"),
            "classes": ("collapse",),
        }),
    )

    actions = ["approve_providers", "reject_providers"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user").prefetch_related("service_categories")

    # ── Display helpers ──

    @admin.display(description="Owner", ordering="user__full_name")
    def owner_name(self, obj):
        return obj.user.full_name

    @admin.display(description="Phone", ordering="user__phone_number")
    def owner_phone(self, obj):
        return obj.user.phone_number

    @admin.display(description="Area")
    def area(self, obj):
        return obj.address[:40] if obj.address else "—"

    @admin.display(description="Verification")
    def verification_badge(self, obj):
        styles = {
            "PENDING": ("⏳ Pending", "#ffc107", "#000"),
            "APPROVED": ("✅ Approved", "#28a745", "#fff"),
            "REJECTED": ("❌ Rejected", "#dc3545", "#fff"),
            "SUSPENDED": ("🚫 Suspended", "#6c757d", "#fff"),
        }
        label, bg, fg = styles.get(obj.verification_status, ("?", "#ccc", "#000"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:12px;font-size:.75rem;font-weight:600;">{}</span>',
            bg, fg, label,
        )

    @admin.display(description="Subscription")
    def subscription_badge(self, obj):
        styles = {
            "ACTIVE": ("Active", "#28a745", "#fff"),
            "TRIAL": ("Trial", "#17a2b8", "#fff"),
            "PENDING_RENEWAL": ("Pending", "#ffc107", "#000"),
            "EXPIRED": ("Expired", "#dc3545", "#fff"),
            "NONE": ("None", "#6c757d", "#fff"),
        }
        label, bg, fg = styles.get(obj.subscription_status, ("?", "#ccc", "#000"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:12px;font-size:.75rem;font-weight:600;">{}</span>',
            bg, fg, label,
        )

    @admin.display(description="Documents")
    def document_preview(self, obj):
        """Render document links as clickable previews — no downloads needed."""
        docs = []
        if obj.business_license_url:
            docs.append(
                f'<div style="margin-bottom:8px;"><strong>📄 Business License:</strong><br>'
                f'<a href="{obj.business_license_url}" target="_blank" '
                f'style="color:#2980b9;">{obj.business_license_url}</a></div>'
            )
        if obj.tin_certificate_url:
            docs.append(
                f'<div style="margin-bottom:8px;"><strong>📄 TIN Certificate:</strong><br>'
                f'<a href="{obj.tin_certificate_url}" target="_blank" '
                f'style="color:#2980b9;">{obj.tin_certificate_url}</a></div>'
            )
        if obj.owner_id_url:
            docs.append(
                f'<div style="margin-bottom:8px;"><strong>🪪 Owner ID:</strong><br>'
                f'<a href="{obj.owner_id_url}" target="_blank" '
                f'style="color:#2980b9;">{obj.owner_id_url}</a></div>'
            )
        if docs:
            return format_html(
                '<div style="background:#f8f9fa;padding:12px;border-radius:8px;border:1px solid #dee2e6;">{}</div>',
                "".join(docs),
            )
        return format_html('<span style="color:#aaa;">No documents uploaded.</span>')

    @admin.display(description="Technicians")
    def technicians_table(self, obj):
        if not obj.pk:
            return "—"
        techs = obj.user.technicians.all()
        if not techs.exists():
            return "No technicians found."
        
        rows = "".join(
            f"<tr><td style='padding:6px;border-bottom:1px solid #eee;'>{t.full_name}</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;'>{t.phone_number}</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;'>{', '.join(t.specialties) if t.specialties else '-'}</td></tr>"
            for t in techs
        )
        return format_html(
            "<table style='width:100%;border-collapse:collapse;'>"
            "<thead><tr><th style='text-align:left;padding:6px;background:#f8f9fa;'>Name</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Phone</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Specialties</th></tr></thead>"
            "<tbody>{}</tbody></table>", format_html(rows)
        )

    @admin.display(description="Provider Services")
    def services_table(self, obj):
        if not obj.pk:
            return "—"
        services = obj.user.provider_services.all()
        if not services.exists():
            return "No custom services found."
        
        rows = "".join(
            f"<tr><td style='padding:6px;border-bottom:1px solid #eee;'>{s.name}</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;'>{s.base_price or 'TBD'} ETB</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;'>{'Yes' if s.is_custom else 'No'}</td></tr>"
            for s in services
        )
        return format_html(
            "<table style='width:100%;border-collapse:collapse;'>"
            "<thead><tr><th style='text-align:left;padding:6px;background:#f8f9fa;'>Service Name</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Base Price</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Custom?</th></tr></thead>"
            "<tbody>{}</tbody></table>", format_html(rows)
        )

    @admin.display(description="Spare Parts")
    def parts_table(self, obj):
        if not obj.pk:
            return "—"
        parts = obj.user.spare_parts.all()
        if not parts.exists():
            return "No spare parts in inventory."
        
        rows = "".join(
            f"<tr><td style='padding:6px;border-bottom:1px solid #eee;'>{p.name}</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;'>{p.price} ETB</td>"
            f"<td style='padding:6px;border-bottom:1px solid #eee;font-weight:bold;'>{p.quantity}</td></tr>"
            for p in parts
        )
        return format_html(
            "<table style='width:100%;border-collapse:collapse;'>"
            "<thead><tr><th style='text-align:left;padding:6px;background:#f8f9fa;'>Part Name</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Price</th>"
            "<th style='text-align:left;padding:6px;background:#f8f9fa;'>Quantity</th></tr></thead>"
            "<tbody>{}</tbody></table>", format_html(rows)
        )

    # ── Custom actions ──

    @admin.action(description="✅ Approve selected providers (start 30-day trial)")
    def approve_providers(self, request, queryset):
        now = timezone.now()
        updated = queryset.filter(
            verification_status=ProviderProfile.VerificationStatus.PENDING,
        ).update(
            verification_status=ProviderProfile.VerificationStatus.APPROVED,
            subscription_status=ProviderProfile.SubscriptionStatus.TRIAL,
            trial_start_date=now,
            subscription_end_date=now + timedelta(days=30),
            rejection_reason="",
        )
        self.message_user(
            request,
            f"{updated} provider(s) approved with 30-day free trial.",
            messages.SUCCESS,
        )

    @admin.action(description="❌ Reject selected providers")
    def reject_providers(self, request, queryset):
        """Intermediate page asking for rejection reason."""
        if "apply" in request.POST:
            reason = request.POST.get("rejection_reason", "").strip()
            if not reason:
                self.message_user(request, "Rejection reason is required.", messages.ERROR)
                return
            updated = queryset.filter(
                verification_status=ProviderProfile.VerificationStatus.PENDING,
            ).update(
                verification_status=ProviderProfile.VerificationStatus.REJECTED,
                rejection_reason=reason,
            )
            self.message_user(request, f"{updated} provider(s) rejected.", messages.WARNING)
            return

        return render(request, "admin/provider_reject.html", {
            "title": "Reject Providers",
            "providers": queryset,
            "action_checkbox_name": admin.helpers.ACTION_CHECKBOX_NAME,
            "opts": self.model._meta,
        })


# ═══════════════════════════════════════════════════════════════
# CAR MAKE + VEHICLE MODEL (Metadata)
# ═══════════════════════════════════════════════════════════════

@admin.register(CarMake)
class CarMakeAdmin(ImportExportModelAdmin):
    list_display = ("name", "model_count", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active",)
    inlines = [VehicleModelInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_model_count=Count("models"))

    @admin.display(description="Models", ordering="_model_count")
    def model_count(self, obj):
        return obj._model_count


@admin.register(VehicleModel)
class VehicleModelAdmin(admin.ModelAdmin):
    list_display = ("name", "make")
    list_filter = ("make",)
    search_fields = ("name", "make__name")
    raw_id_fields = ("make",)


# ═══════════════════════════════════════════════════════════════
# OTHER MODELS
# ═══════════════════════════════════════════════════════════════

@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("owner", "make", "model", "plate_number", "year", "last_inspection_date")
    list_filter = ("make",)
    search_fields = ("owner__full_name", "plate_number", "make__name")
    raw_id_fields = ("owner", "make", "model")
    list_select_related = ("owner", "make", "model")





@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "car_make", "plate_number", "rating_avg", "rating_count")
    search_fields = ("user__full_name", "plate_number")
    raw_id_fields = ("user", "car_make")
    list_select_related = ("user", "car_make")
    readonly_fields = ("rating_avg", "rating_count")


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "purpose", "code", "is_used", "expires_at", "created_at")
    list_filter = ("purpose", "is_used")
    search_fields = ("phone_number",)
    readonly_fields = ("phone_number", "code", "purpose", "expires_at", "registration_data")
