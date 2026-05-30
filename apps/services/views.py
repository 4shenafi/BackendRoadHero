"""
Views for the services app — service requests, appointments, reviews, favorites.
"""

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.db.models import Q
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.permissions import IsDriver, IsProvider, IsVerifiedProvider, IsDriverOrProvider
from apps.core.response import success_response, error_response
from apps.users.models import User, ProviderProfile
from .models import (
    ServiceCategory,
    ServiceRequest,
    Appointment,
    Review,
    FavoriteProvider,
    CommonIssuePrice,
)
from .serializers import (
    ServiceCategorySerializer,
    ServiceRequestCreateSerializer,
    ServiceRequestSerializer,
    AppointmentSerializer,
    ReviewSerializer,
    FavoriteProviderSerializer,
    CommonIssuePriceSerializer,
)


# ──────────────────── Service Categories ────────────────────


class ServiceCategoryListView(generics.ListAPIView):
    """List all active service categories. Cached for 1 hour."""

    serializer_class = ServiceCategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = ServiceCategory.objects.filter(is_active=True)
    pagination_class = None

    @classmethod
    def as_view(cls, **initkwargs):
        from django.views.decorators.cache import cache_page
        view = super().as_view(**initkwargs)
        return cache_page(60 * 60)(view)  # 1 hour


# ──────────────────── Service Requests — Driver ────────────────────


class ServiceRequestListCreateView(generics.ListCreateAPIView):
    """
    GET: List the authenticated user's service requests (history).
    POST: Create a new service request (drivers only).
    """

    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ServiceRequestCreateSerializer
        return ServiceRequestSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_driver:
            return ServiceRequest.objects.filter(driver=user).select_related(
                "provider", "category"
            )
        elif user.is_provider:
            return ServiceRequest.objects.filter(provider=user).select_related(
                "driver", "category"
            )
        return ServiceRequest.objects.none()


class ServiceRequestDetailView(generics.RetrieveDestroyAPIView):
    """
    GET: Service request detail.
    DELETE: Remove from history (only CLOSED/CANCELLED).
    """

    serializer_class = ServiceRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return ServiceRequest.objects.filter(
            driver=user
        ) | ServiceRequest.objects.filter(provider=user)

    def perform_destroy(self, instance):
        if instance.status not in (
            ServiceRequest.Status.COMPLETED,
            ServiceRequest.Status.CANCELLED,
        ):
            from rest_framework.exceptions import ValidationError
            raise ValidationError("Can only delete completed or cancelled requests.")
        instance.delete()


class CancelRequestView(APIView):
    """Cancel an active service request (driver only)."""

    permission_classes = [IsAuthenticated, IsDriver]

    def patch(self, request, pk):
        try:
            service_request = ServiceRequest.objects.get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response("Request not found.", status=status.HTTP_404_NOT_FOUND)

        reason = request.data.get("cancellation_reason", "")
        try:
            service_request.cancellation_reason = reason
            service_request.transition_to(ServiceRequest.Status.CANCELLED)
            return success_response(data={"message": "Request cancelled."})
        except DjangoValidationError as e:
            return error_response(str(e.message), status=status.HTTP_400_BAD_REQUEST)


class ResubmitRequestView(APIView):
    """Resubmit a cancelled/rejected request to search for new providers."""

    permission_classes = [IsAuthenticated, IsDriver]

    def post(self, request, pk):
        try:
            original = ServiceRequest.objects.get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response("Request not found.", status=status.HTTP_404_NOT_FOUND)

        if original.status not in (
            ServiceRequest.Status.CANCELLED,
            ServiceRequest.Status.COMPLETED,
        ):
            return error_response(
                "Can only resubmit cancelled/completed requests.",
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_request = ServiceRequest.objects.create(
            driver=request.user,
            category=original.category,
            is_scheduled=original.is_scheduled,
            description=original.description,
            incident_location=original.incident_location,
            incident_address=original.incident_address,
        )

        return success_response(
            data=ServiceRequestSerializer(new_request).data,
            status=status.HTTP_201_CREATED,
        )


# ──────────────────── Service Requests — Provider ────────────────────


class IncomingRequestsView(generics.ListAPIView):
    """List incoming/pending service requests for a provider."""

    serializer_class = ServiceRequestSerializer
    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get_queryset(self):
        return ServiceRequest.objects.filter(
            status=ServiceRequest.Status.PENDING,
            provider__isnull=True,
        ).select_related("driver", "category")


class AcceptRequestView(APIView):
    """
    Provider accepts a service request.
    Uses select_for_update() to prevent race conditions.
    """

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        try:
            with transaction.atomic():
                service_request = (
                    ServiceRequest.objects.select_for_update()
                    .get(pk=pk, status=ServiceRequest.Status.PENDING)
                )
                service_request.provider = request.user
                service_request.transition_to(ServiceRequest.Status.ACCEPTED)

                return success_response(
                    data=ServiceRequestSerializer(service_request).data,
                )

        except ServiceRequest.DoesNotExist:
            return error_response(
                "Request not found or already taken.",
                status=status.HTTP_404_NOT_FOUND,
            )
        except DjangoValidationError as e:
            return error_response(str(e.message), status=status.HTTP_400_BAD_REQUEST)


class RejectRequestView(APIView):
    """Provider rejects a service request — returns it to WAITING."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        try:
            service_request = ServiceRequest.objects.get(
                pk=pk, provider=request.user, status=ServiceRequest.Status.ACCEPTED,
            )
            service_request.provider = None
            service_request.transition_to(ServiceRequest.Status.PENDING)
            return success_response(data={"message": "Request rejected. Returned to queue."})
        except ServiceRequest.DoesNotExist:
            return error_response("Request not found.", status=status.HTTP_404_NOT_FOUND)


class UpdateRequestStatusView(APIView):
    """Provider updates request status (ASSIGNED → CONNECTED → CLOSED)."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def patch(self, request, pk):
        new_status = request.data.get("status")
        if not new_status:
            return error_response("Status field is required.", status=status.HTTP_400_BAD_REQUEST)

        try:
            service_request = ServiceRequest.objects.get(pk=pk, provider=request.user)
            service_request.transition_to(new_status)
            return success_response(
                data=ServiceRequestSerializer(service_request).data,
            )
        except ServiceRequest.DoesNotExist:
            return error_response("Request not found.", status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as e:
            return error_response(str(e.message), status=status.HTTP_400_BAD_REQUEST)


# ──────────────────── Nearby Providers ────────────────────


class NearbyProvidersView(APIView):
    """
    Find nearby service providers with comprehensive optional filters.

    All filters are optional. When radius_km is omitted, ALL approved
    providers with a location are returned, sorted by distance.

    Query params:
      latitude (required), longitude (required),
      radius_km, is_online, category_id, min_rating,
      is_verified, search, sort_by (distance|rating|name), limit
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # --- Parse coordinates ---
        try:
            lat = float(request.query_params.get("latitude", 0))
            lng = float(request.query_params.get("longitude", 0))
        except (ValueError, TypeError):
            return error_response("Invalid coordinates.", status=status.HTTP_400_BAD_REQUEST)

        if lat == 0 or lng == 0:
            return error_response(
                "Latitude and longitude are required.",
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.core.validators import validate_ethiopia_coordinates
        try:
            validate_ethiopia_coordinates(lat, lng)
        except Exception as e:
            return error_response(str(e), status=status.HTTP_400_BAD_REQUEST)

        user_point = Point(lng, lat, srid=4326)

        # --- Base queryset: approved providers with a location ---
        providers = ProviderProfile.objects.filter(
            verification_status=ProviderProfile.VerificationStatus.APPROVED,
            location__isnull=False,
        ).annotate(
            distance=Distance("location", user_point),
        ).select_related("user")

        # --- Optional radius filter ---
        radius_km_raw = request.query_params.get("radius_km")
        if radius_km_raw is not None:
            try:
                radius_km = float(radius_km_raw)
            except (ValueError, TypeError):
                return error_response("Invalid radius_km.", status=status.HTTP_400_BAD_REQUEST)
            radius_deg = radius_km / 111.32
            providers = providers.filter(
                location__dwithin=(user_point, radius_deg),
            )

        # --- Optional is_online filter ---
        is_online_raw = request.query_params.get("is_online")
        if is_online_raw is not None:
            providers = providers.filter(
                is_online=is_online_raw.lower() in ("true", "1", "yes"),
            )

        # --- Optional category_id filter ---
        category_id = request.query_params.get("category_id")
        if category_id:
            providers = providers.filter(service_categories__id=category_id)

        # --- Optional min_rating filter ---
        min_rating_raw = request.query_params.get("min_rating")
        if min_rating_raw is not None:
            try:
                min_rating = float(min_rating_raw)
            except (ValueError, TypeError):
                return error_response("Invalid min_rating.", status=status.HTTP_400_BAD_REQUEST)
            providers = providers.filter(rating_avg__gte=min_rating)

        # --- Optional is_verified filter ---
        is_verified_raw = request.query_params.get("is_verified")
        if is_verified_raw is not None:
            if is_verified_raw.lower() in ("true", "1", "yes"):
                providers = providers.filter(is_verified=True)

        # --- Optional search filter ---
        search = request.query_params.get("search", "").strip()
        if search:
            providers = providers.filter(
                Q(business_name__icontains=search) |
                Q(user__full_name__icontains=search)
            )

        # --- Sorting ---
        sort_by = request.query_params.get("sort_by", "distance")
        if sort_by == "rating":
            providers = providers.order_by("-rating_avg", "distance")
        elif sort_by == "name":
            providers = providers.order_by("business_name", "distance")
        else:
            providers = providers.order_by("distance")

        # --- Limit ---
        try:
            limit = int(request.query_params.get("limit", 50))
            limit = min(max(limit, 1), 100)
        except (ValueError, TypeError):
            limit = 50

        results = []
        for profile in providers.distinct()[:limit]:
            results.append({
                "provider_id": profile.user.id,
                "name": profile.business_name or profile.user.full_name,
                "business_name": profile.business_name,
                "public_phone": profile.public_phone or "",
                "distance_km": round(profile.distance.km, 2) if profile.distance else None,
                "rating": float(profile.rating_avg),
                "review_count": profile.rating_count,
                "is_online": profile.is_online,
                "is_verified": profile.is_verified,
                "services": list(
                    profile.service_categories.values_list("name", flat=True)
                ),
                "specialties": profile.service_specializations or [],
                "address": profile.address,
                "location": {
                    "lat": profile.location.y,
                    "lng": profile.location.x,
                } if profile.location else None,
            })

        return success_response(data={"count": len(results), "results": results})


# ──────────────────── Appointments ────────────────────


class AppointmentListCreateView(generics.ListCreateAPIView):
    """List or create appointments."""

    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_driver:
            return Appointment.objects.filter(driver=user).select_related("garage")
        elif user.is_provider:
            return Appointment.objects.filter(garage=user).select_related("driver")
        return Appointment.objects.none()


class AppointmentDetailView(generics.RetrieveAPIView):
    """Get appointment details."""

    serializer_class = AppointmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return Appointment.objects.filter(driver=user) | Appointment.objects.filter(garage=user)


class ConfirmAppointmentView(APIView):
    """Provider confirms an appointment."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            appointment = Appointment.objects.get(
                pk=pk, garage=request.user, status=Appointment.Status.PENDING,
            )
            appointment.status = Appointment.Status.CONFIRMED
            appointment.save(update_fields=["status", "updated_at"])
            return success_response(data={"message": "Appointment confirmed."})
        except Appointment.DoesNotExist:
            return error_response("Appointment not found.", status=status.HTTP_404_NOT_FOUND)


class RejectAppointmentView(APIView):
    """Provider rejects an appointment."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            appointment = Appointment.objects.get(
                pk=pk, garage=request.user, status=Appointment.Status.PENDING,
            )
            appointment.status = Appointment.Status.REJECTED
            appointment.rejection_reason = request.data.get("reason", "")
            appointment.save(update_fields=["status", "rejection_reason", "updated_at"])
            return success_response(data={"message": "Appointment rejected."})
        except Appointment.DoesNotExist:
            return error_response("Appointment not found.", status=status.HTTP_404_NOT_FOUND)


# ──────────────────── Reviews ────────────────────


class ReviewCreateView(APIView):
    """Create a review for a completed service request."""

    permission_classes = [IsAuthenticated, IsDriver]

    def post(self, request, pk):
        try:
            service_request = ServiceRequest.objects.get(
                pk=pk, driver=request.user, status=ServiceRequest.Status.COMPLETED,
            )
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Completed request not found.",
                status=status.HTTP_404_NOT_FOUND,
            )

        if hasattr(service_request, "review"):
            return error_response(
                "This request has already been reviewed.",
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(
            service_request=service_request,
            driver=request.user,
            provider=service_request.provider,
        )

        return success_response(data=serializer.data, status=status.HTTP_201_CREATED)


# ──────────────────── Favorites ────────────────────


class FavoriteListCreateView(generics.ListCreateAPIView):
    """List or add favorite providers."""

    serializer_class = FavoriteProviderSerializer
    permission_classes = [IsAuthenticated, IsDriver]

    def get_queryset(self):
        return FavoriteProvider.objects.filter(
            driver=self.request.user
        ).select_related("provider")


class FavoriteDeleteView(generics.DestroyAPIView):
    """Remove a provider from favorites."""

    permission_classes = [IsAuthenticated, IsDriver]

    def get_queryset(self):
        return FavoriteProvider.objects.filter(driver=self.request.user)


# ──────────────────── Common Issue Prices ────────────────────


class CommonIssuePriceListCreateView(generics.ListCreateAPIView):
    """List or create common issue prices (provider only for create)."""

    serializer_class = CommonIssuePriceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_provider:
            return CommonIssuePrice.objects.filter(provider=user)
        return CommonIssuePrice.objects.all()

    def perform_create(self, serializer):
        serializer.save(provider=self.request.user)


class CommonIssuePriceUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    """Update or delete a common issue price (owner only)."""

    serializer_class = CommonIssuePriceSerializer
    permission_classes = [IsAuthenticated, IsProvider]

    def get_queryset(self):
        return CommonIssuePrice.objects.filter(provider=self.request.user)
