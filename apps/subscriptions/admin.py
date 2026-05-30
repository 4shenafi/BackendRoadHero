"""
Admin configuration for the subscriptions app.

Features:
- SubscriptionPlanAdmin with features display
- PaymentRecordAdmin with "Manually Approve Payment" action, status badges, import/export
"""

from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html
from datetime import timedelta
from import_export import resources
from import_export.admin import ImportExportModelAdmin

from .models import SubscriptionPlan, PaymentRecord


class PaymentRecordResource(resources.ModelResource):
    class Meta:
        model = PaymentRecord
        fields = (
            "id", "provider__full_name", "plan__name", "amount", "currency",
            "status", "payment_type", "chapa_tx_ref", "transaction_reference",
            "subscription_start", "subscription_end", "created_at",
        )
        export_order = fields


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "price_display", "duration_days", "features_display", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)

    @admin.display(description="Price (ETB)")
    def price_display(self, obj):
        return f"{obj.price:,.2f}"

    @admin.display(description="Features")
    def features_display(self, obj):
        if obj.features:
            badges = "".join(
                f'<span style="background:#e8f4fd;color:#1a5276;padding:1px 8px;'
                f'border-radius:10px;font-size:.7rem;margin-right:4px;">{f}</span>'
                for f in obj.features[:5]
            )
            return format_html(badges)
        return "—"


@admin.register(PaymentRecord)
class PaymentRecordAdmin(ImportExportModelAdmin):
    resource_class = PaymentRecordResource

    list_display = (
        "id", "provider_name", "plan", "amount_display",
        "status_badge", "payment_type_badge", "tx_ref",
        "subscription_period", "created_at",
    )
    list_filter = ("status", "payment_type")
    search_fields = ("provider__full_name", "chapa_tx_ref", "transaction_reference")
    raw_id_fields = ("provider", "plan")
    list_select_related = ("provider", "plan")
    date_hierarchy = "created_at"
    list_per_page = 25

    readonly_fields = (
        "chapa_response", "created_at", "updated_at",
        "subscription_start", "subscription_end",
    )

    actions = ["manually_approve_payment"]

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Amount (ETB)")
    def amount_display(self, obj):
        return f"{obj.amount:,.2f} {obj.currency}"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "PENDING": ("#ffc107", "#000"),
            "COMPLETED": ("#28a745", "#fff"),
            "FAILED": ("#dc3545", "#fff"),
            "REFUNDED": ("#6c757d", "#fff"),
        }
        bg, fg = colors.get(obj.status, ("#ccc", "#000"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:12px;'
            'font-size:.75rem;font-weight:600;">{}</span>',
            bg, fg, obj.get_status_display(),
        )

    @admin.display(description="Type")
    def payment_type_badge(self, obj):
        if obj.payment_type == "GATEWAY":
            return format_html(
                '<span style="background:#007bff;color:#fff;padding:2px 8px;border-radius:10px;font-size:.7rem;">Gateway</span>'
            )
        return format_html(
            '<span style="background:#fd7e14;color:#fff;padding:2px 8px;border-radius:10px;font-size:.7rem;">Manual</span>'
        )

    @admin.display(description="Tx Ref")
    def tx_ref(self, obj):
        ref = obj.transaction_reference or obj.chapa_tx_ref
        if len(ref) > 25:
            return ref[:25] + "..."
        return ref

    @admin.display(description="Subscription Period")
    def subscription_period(self, obj):
        if obj.subscription_start and obj.subscription_end:
            return f"{obj.subscription_start.strftime('%d-%m-%Y')} → {obj.subscription_end.strftime('%d-%m-%Y')}"
        return "—"

    @admin.action(description="💳 Manually approve payment (extend subscription)")
    def manually_approve_payment(self, request, queryset):
        """Approve pending manual payments and extend provider subscriptions."""
        from apps.users.models import ProviderProfile

        now = timezone.now()
        approved = 0

        for record in queryset.filter(status=PaymentRecord.Status.PENDING):
            duration = record.plan.duration_days if record.plan else 30

            record.status = PaymentRecord.Status.COMPLETED
            record.subscription_start = now
            record.subscription_end = now + timedelta(days=duration)
            record.save(update_fields=[
                "status", "subscription_start", "subscription_end",
            ])

            # Update provider profile subscription
            try:
                profile = record.provider.provider_profile
                profile.subscription_status = ProviderProfile.SubscriptionStatus.ACTIVE
                profile.subscription_end_date = record.subscription_end
                profile.save(update_fields=["subscription_status", "subscription_end_date"])
            except ProviderProfile.DoesNotExist:
                pass

            approved += 1

        self.message_user(
            request,
            f"{approved} payment(s) approved and subscription(s) extended.",
            messages.SUCCESS,
        )
