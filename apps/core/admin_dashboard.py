"""
Custom admin dashboard view providing KPI cards and quick-action tables.
Overrides the default Jazzmin home page with actionable intelligence.
"""

from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone


@staff_member_required
def admin_dashboard(request):
    """Render the custom KPI dashboard for the admin home page."""
    from apps.users.models import User, ProviderProfile
    from apps.services.models import ServiceRequest
    from apps.subscriptions.models import PaymentRecord

    now = timezone.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # ── KPI Cards ──
    active_drivers = User.objects.filter(
        role=User.Role.DRIVER, is_active=True, is_verified=True,
    ).count()

    pending_verifications = ProviderProfile.objects.filter(
        verification_status=ProviderProfile.VerificationStatus.PENDING,
    ).count()

    active_requests = ServiceRequest.objects.filter(
        status__in=[
            ServiceRequest.Status.PENDING,
            ServiceRequest.Status.ACCEPTED,
            ServiceRequest.Status.EN_ROUTE,
            ServiceRequest.Status.ARRIVED,
            ServiceRequest.Status.IN_PROGRESS,
        ],
    ).count()

    monthly_revenue = PaymentRecord.objects.filter(
        status=PaymentRecord.Status.COMPLETED,
        created_at__gte=month_start,
    ).aggregate(total=Sum("amount"))["total"] or 0

    # ── Pending Verifications Table (top 5) ──
    pending_providers = (
        ProviderProfile.objects
        .filter(verification_status=ProviderProfile.VerificationStatus.PENDING)
        .select_related("user")
        .order_by("created_at")[:5]
    )

    # ── Recent Cancelled / Rejected Jobs (last 5) ──
    recent_cancelled = (
        ServiceRequest.objects
        .filter(status__in=[
            ServiceRequest.Status.CANCELLED,
            ServiceRequest.Status.REJECTED,
        ])
        .select_related("driver", "provider", "category")
        .order_by("-updated_at")[:5]
    )

    # Merge admin site context (provides sidebar, branding, etc.)
    context = {
        **admin.site.each_context(request),
        "title": "Dashboard",
        "app_list": admin.site.get_app_list(request),
        "kpi": {
            "active_drivers": active_drivers,
            "pending_verifications": pending_verifications,
            "active_requests": active_requests,
            "monthly_revenue": f"{monthly_revenue:,.2f}",
        },
        "pending_providers": pending_providers,
        "recent_cancelled": recent_cancelled,
        "has_permission": True,
    }

    return render(request, "admin/index.html", context)
