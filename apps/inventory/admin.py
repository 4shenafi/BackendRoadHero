"""
Admin configuration for the inventory app.

Features:
- SparePartAdmin with low-stock highlighting and import/export
- SparePartCategoryAdmin with parts count
"""

from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html
from import_export.admin import ImportExportModelAdmin

from .models import SparePartCategory, SparePart


@admin.register(SparePartCategory)
class SparePartCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parts_count", "description_preview")
    search_fields = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_parts_count=Count("parts"))

    @admin.display(description="Parts", ordering="_parts_count")
    def parts_count(self, obj):
        return obj._parts_count

    @admin.display(description="Description")
    def description_preview(self, obj):
        return obj.description[:60] + "..." if len(obj.description) > 60 else obj.description or "—"


@admin.register(SparePart)
class SparePartAdmin(ImportExportModelAdmin):
    list_display = (
        "name", "provider_name", "category", "price_display",
        "stock_display", "is_available",
    )
    list_filter = ("category",)
    search_fields = ("name", "provider__full_name")
    raw_id_fields = ("provider", "category")
    list_select_related = ("provider", "category")
    list_per_page = 30

    @admin.display(description="Provider", ordering="provider__full_name")
    def provider_name(self, obj):
        return obj.provider.full_name

    @admin.display(description="Price (ETB)")
    def price_display(self, obj):
        return f"{obj.price:,.2f}"

    @admin.display(description="Stock")
    def stock_display(self, obj):
        if obj.quantity <= obj.low_stock_threshold:
            return format_html(
                '<span style="background:#dc3545;color:#fff;padding:2px 10px;'
                'border-radius:12px;font-size:.75rem;font-weight:600;">⚠ {}</span>',
                obj.quantity,
            )
        return format_html(
            '<span style="background:#28a745;color:#fff;padding:2px 10px;'
            'border-radius:12px;font-size:.75rem;font-weight:600;">{}</span>',
            obj.quantity,
        )
