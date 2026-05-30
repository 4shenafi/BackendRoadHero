"""
Analytics and admin views.
Provider verification, request monitoring, reports, and dashboards.
"""

from django.db.models import Count, Avg, Q
from django.utils import timezone
from datetime import timedelta
from rest_framework import generics, status, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsAdmin, IsProvider
from apps.users.models import User, ProviderProfile
from apps.users.serializers import ProviderPublicSerializer
from apps.services.models import ServiceRequest, Review
from apps.notifications.models import Notification


# ──────────────────── Admin Views ────────────────────


class PendingProvidersView(generics.ListAPIView):
    """List providers pending verification."""

    serializer_class = ProviderPublicSerializer
    permission_classes = [IsAuthenticated, IsAdmin]

    def get_queryset(self):
        return User.objects.filter(
            provider_profile__verification_status=ProviderProfile.VerificationStatus.PENDING,
        ).select_related("provider_profile")


class VerifyProviderView(APIView):
    """Approve, reject, or suspend a provider."""

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, pk):
        action = request.data.get("action")  # approve, reject, suspend
        reason = request.data.get("reason", "")

        valid_actions = {"approve", "reject", "suspend"}
        if action not in valid_actions:
            return Response(
                {"success": False, "message": f"Action must be one of: {valid_actions}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            profile = ProviderProfile.objects.get(user_id=pk)
        except ProviderProfile.DoesNotExist:
            return Response(
                {"success": False, "message": "Provider not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        status_map = {
            "approve": ProviderProfile.VerificationStatus.APPROVED,
            "reject": ProviderProfile.VerificationStatus.REJECTED,
            "suspend": ProviderProfile.VerificationStatus.SUSPENDED,
        }
        profile.verification_status = status_map[action]
        if reason:
            profile.rejection_reason = reason
        profile.save(update_fields=["verification_status", "rejection_reason"])

        # Notify the provider
        Notification.objects.create(
            user=profile.user,
            title=f"Verification {action.title()}d",
            message=f"Your account has been {action}d." + (f" Reason: {reason}" if reason else ""),
            notification_type=Notification.Type.VERIFICATION,
        )

        return Response(
            {"success": True, "message": f"Provider {action}d successfully."},
            status=status.HTTP_200_OK,
        )


class AdminRequestMonitorView(generics.ListAPIView):
    """Monitor all service requests (admin only)."""

    permission_classes = [IsAuthenticated, IsAdmin]

    def get_queryset(self):
        from apps.services.serializers import ServiceRequestSerializer
        return ServiceRequest.objects.all().select_related("driver", "provider", "category")

    def get_serializer_class(self):
        from apps.services.serializers import ServiceRequestSerializer
        return ServiceRequestSerializer


class GenerateReportView(APIView):
    """Generate usage reports (admin only)."""

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        period = request.query_params.get("period", "30")  # days
        try:
            days = int(period)
        except ValueError:
            days = 30

        since = timezone.now() - timedelta(days=days)

        # Aggregate stats
        total_requests = ServiceRequest.objects.filter(created_at__gte=since).count()
        completed = ServiceRequest.objects.filter(
            status=ServiceRequest.Status.COMPLETED, completed_at__gte=since,
        ).count()
        cancelled = ServiceRequest.objects.filter(
            status=ServiceRequest.Status.CANCELLED, cancelled_at__gte=since,
        ).count()

        new_drivers = User.objects.filter(
            role=User.Role.DRIVER, created_at__gte=since,
        ).count()
        new_providers = User.objects.filter(
            role=User.Role.SERVICE_PROVIDER,
            created_at__gte=since,
        ).count()

        avg_rating = Review.objects.filter(
            created_at__gte=since,
        ).aggregate(avg=Avg("rating"))["avg"]

        return Response(
            {
                "success": True,
                "data": {
                    "period_days": days,
                    "total_requests": total_requests,
                    "completed_requests": completed,
                    "cancelled_requests": cancelled,
                    "completion_rate": round(completed / max(total_requests, 1) * 100, 1),
                    "new_drivers": new_drivers,
                    "new_providers": new_providers,
                    "average_rating": round(avg_rating, 2) if avg_rating else None,
                },
            },
            status=status.HTTP_200_OK,
        )


class BroadcastAnnouncementView(APIView):
    """Broadcast a system announcement to all users or specific roles."""

    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request):
        title = request.data.get("title", "").strip()
        message = request.data.get("message", "").strip()
        target_role = request.data.get("role")  # optional filter

        if not title or not message:
            return Response(
                {"success": False, "message": "Title and message are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        users = User.objects.filter(is_active=True)
        if target_role:
            users = users.filter(role=target_role)

        notifications = [
            Notification(
                user=user,
                title=title,
                message=message,
                notification_type=Notification.Type.SYSTEM,
            )
            for user in users
        ]
        Notification.objects.bulk_create(notifications)

        return Response(
            {"success": True, "message": f"Announcement sent to {len(notifications)} users."},
            status=status.HTTP_201_CREATED,
        )


class AdminDashboardView(APIView):
    """System metrics and live stats for the admin dashboard."""

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        now = timezone.now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)

        return Response(
            {
                "success": True,
                "data": {
                    "users": {
                        "total_drivers": User.objects.filter(role=User.Role.DRIVER).count(),
                        "total_providers": User.objects.filter(
                            role=User.Role.SERVICE_PROVIDER,
                        ).count(),
                        "online_providers": ProviderProfile.objects.filter(is_online=True).count(),
                        "pending_verification": ProviderProfile.objects.filter(
                            verification_status=ProviderProfile.VerificationStatus.PENDING,
                        ).count(),
                    },
                    "requests": {
                        "active": ServiceRequest.objects.filter(
                            status__in=ServiceRequest.ACTIVE_STATUSES,
                        ).count(),
                        "today": ServiceRequest.objects.filter(created_at__gte=today).count(),
                        "total": ServiceRequest.objects.count(),
                    },
                },
            },
            status=status.HTTP_200_OK,
        )


# ──────────────────── Provider Analytics ────────────────────


class ProviderAnalyticsView(APIView):
    """Analytics for the authenticated provider."""

    permission_classes = [IsAuthenticated, IsProvider]

    def get(self, request):
        user = request.user
        period = request.query_params.get("period", "30")
        try:
            days = int(period)
        except ValueError:
            days = 30

        since = timezone.now() - timedelta(days=days)

        requests = ServiceRequest.objects.filter(provider=user, created_at__gte=since)

        return Response(
            {
                "success": True,
                "data": {
                    "period_days": days,
                    "total_requests": requests.count(),
                    "completed": requests.filter(status=ServiceRequest.Status.COMPLETED).count(),
                    "cancelled": requests.filter(status=ServiceRequest.Status.CANCELLED).count(),
                    "rating_avg": str(user.provider_profile.rating_avg),
                    "rating_count": user.provider_profile.rating_count,
                },
            },
            status=status.HTTP_200_OK,
        )
