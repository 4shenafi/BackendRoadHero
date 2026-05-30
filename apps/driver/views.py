"""
Driver App views — all driver-facing API endpoints.

This module implements the Driver App API Specification v1.0.
All endpoints are mounted under /api/v1/driver/.
"""

import json
import logging
import random
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView as BaseTokenRefreshView

from apps.core.permissions import IsDriver
from apps.core.response import success_response, error_response
from apps.core.notification_utils import create_and_push
from apps.inventory.models import SparePart, SparePartCategory
from apps.notifications.models import Notification
from apps.services.models import (
    CommonIssuePrice,
    DriverPayment,
    FavoriteProvider,
    Review,
    ServiceCategory,
    ServiceRequest,
)
from apps.provider.models import SupportThread, SupportMessage
from apps.users.models import (
    CarMake,
    OTPCode,
    ProviderProfile,
    User,
    Vehicle,
    VehicleModel,
)

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
# 3. AUTHENTICATION & ONBOARDING
# ══════════════════════════════════════════════════════════════════


class DriverRegisterView(APIView):
    """
    POST /auth/register
    Step 1: Validate input, store pending data, send OTP.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "").strip()
        full_name = request.data.get("full_name", "").strip()
        password = request.data.get("password", "")
        vehicle_data = request.data.get("vehicle")

        # Validation
        if not phone:
            return error_response("Phone number is required.", error_code="INVALID_PHONE")
        if not full_name:
            return error_response("Full name is required.", error_code="VALIDATION_ERROR")
        if not password or len(password) < 8:
            return error_response(
                "Password must be at least 8 characters.", error_code="VALIDATION_ERROR",
            )

        from apps.core.validators import validate_phone_number
        try:
            validate_phone_number(phone)
        except serializers.ValidationError:
            return error_response(
                "Enter a valid Ethiopian phone number.", error_code="INVALID_PHONE",
            )

        if User.objects.filter(phone_number=phone).exists():
            return error_response(
                "A user with this phone number already exists.",
                error_code="USER_EXISTS",
                status=status.HTTP_409_CONFLICT,
            )

        # Invalidate previous OTPs
        OTPCode.objects.filter(
            phone_number=phone, purpose=OTPCode.Purpose.REGISTRATION, is_used=False,
        ).update(is_used=True)

        # Generate OTP
        code = str(random.randint(100000, 999999))

        # Store pending registration data in OTP record
        registration_payload = {
            "phone_number": phone,
            "full_name": full_name,
            "password": password,
        }
        if vehicle_data:
            registration_payload["vehicle"] = vehicle_data

        OTPCode.objects.create(
            phone_number=phone,
            code=code,
            purpose=OTPCode.Purpose.REGISTRATION,
            expires_at=timezone.now() + timedelta(minutes=5),
            registration_data=registration_payload,
        )

        # TODO: Send SMS via Ethiopian gateway
        return success_response(
            message="OTP sent successfully.",
            data={"debug_code": code},  # Remove in production
        )


class DriverVerifyOTPView(APIView):
    """
    POST /auth/verify-otp
    Step 2: Verify OTP → create user → return JWT.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "").strip()
        otp_code = request.data.get("otp", "").strip()

        if not phone or not otp_code:
            return error_response(
                "Phone number and OTP are required.", error_code="VALIDATION_ERROR",
            )

        otp = OTPCode.objects.filter(
            phone_number=phone,
            code=otp_code,
            purpose=OTPCode.Purpose.REGISTRATION,
            is_used=False,
        ).order_by("-created_at").first()

        if not otp:
            return error_response("Invalid OTP code.", error_code="INVALID_OTP")

        if otp.is_expired:
            return error_response("OTP has expired.", error_code="OTP_EXPIRED")

        otp.is_used = True
        otp.save(update_fields=["is_used"])

        reg_data = otp.registration_data
        if not reg_data:
            return error_response(
                "Registration data not found. Please register again.",
                error_code="REGISTRATION_EXPIRED",
            )

        # Create user
        user = User.objects.create_user(
            phone_number=reg_data["phone_number"],
            full_name=reg_data["full_name"],
            role=User.Role.DRIVER,
            password=reg_data["password"],
        )
        user.is_verified = True
        user.save(update_fields=["is_verified"])

        # Create vehicle if provided
        vehicle_data = reg_data.get("vehicle")
        if vehicle_data:
            Vehicle.objects.create(
                owner=user,
                make_id=vehicle_data.get("make_id"),
                model_id=vehicle_data.get("model_id"),
                plate_number=vehicle_data.get("plate_number", ""),
            )

        # Generate JWT
        refresh = RefreshToken.for_user(user)

        return success_response(
            data={
                "token": str(refresh.access_token),
                "refresh": str(refresh),
                "user": _serialize_driver_user(user),
            },
            status=status.HTTP_201_CREATED,
        )


class DriverLoginView(APIView):
    """POST /auth/login — Phone + password login with optional device_token."""

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "")
        password = request.data.get("password", "")
        device_token = request.data.get("device_token", "")

        user = authenticate(username=phone, password=password)
        if not user:
            return error_response(
                "Invalid phone number or password.",
                error_code="UNAUTHORIZED",
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return error_response(
                "Account is deactivated.",
                error_code="UNAUTHORIZED",
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_verified:
            return error_response(
                "Account is not verified. Please verify your phone number.",
                error_code="UNVERIFIED_ACCOUNT",
                status=status.HTTP_403_FORBIDDEN,
            )

        # Save FCM device token
        if device_token:
            user.device_token = device_token
            user.save(update_fields=["device_token"])

        refresh = RefreshToken.for_user(user)

        from apps.users.serializers import ProfileSerializer

        return success_response(
            data={
                "token": str(refresh.access_token),
                "refresh": str(refresh),
                "user": ProfileSerializer(user).data,
            },
        )


class DriverLogoutView(APIView):
    """POST /auth/logout — Blacklist JWT and clear device_token."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()

            # Clear FCM token
            request.user.device_token = ""
            request.user.save(update_fields=["device_token"])

            return success_response(message="Logged out successfully.")
        except Exception:
            return error_response("Invalid token.", error_code="BAD_REQUEST")


class DriverTokenRefreshView(BaseTokenRefreshView):
    """Refresh access token using refresh token."""
    pass


class DriverForgotPasswordView(APIView):
    """POST /auth/forgot-password — Request password reset OTP."""

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "").strip()
        msg = "If the phone number is registered, an OTP will be sent."

        if not phone or not User.objects.filter(phone_number=phone).exists():
            return success_response(message=msg)

        code = str(random.randint(100000, 999999))
        OTPCode.objects.create(
            phone_number=phone,
            code=code,
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        return success_response(
            message=msg,
            data={"debug_code": code},  # Remove in production
        )


class DriverResetPasswordView(APIView):
    """POST /auth/reset-password — Reset password after OTP verification."""

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "")
        otp_code = request.data.get("otp", "")
        new_password = request.data.get("new_password", "")

        if not all([phone, otp_code, new_password]):
            return error_response(
                "Phone number, OTP, and new password are required.",
                error_code="VALIDATION_ERROR",
            )

        otp = OTPCode.objects.filter(
            phone_number=phone,
            code=otp_code,
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            is_used=False,
        ).order_by("-created_at").first()

        if not otp or otp.is_expired:
            return error_response(
                "Invalid or expired OTP.", error_code="INVALID_OTP",
            )

        try:
            user = User.objects.get(phone_number=phone)
            user.set_password(new_password)
            user.save(update_fields=["password"])
            otp.is_used = True
            otp.save(update_fields=["is_used"])
            return success_response(message="Password reset successful.")
        except User.DoesNotExist:
            return error_response(
                "User not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )


# ══════════════════════════════════════════════════════════════════
# 4. PROFILE, SETTINGS & PAYMENTS
# ══════════════════════════════════════════════════════════════════


class DriverProfileSerializer(serializers.ModelSerializer):
    """Profile serializer for GET/PUT /users/me."""

    vehicles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "phone_number", "full_name", "email",
            "profile_picture_url", "role", "language",
            "is_verified", "push_notifications", "vehicles",
        ]
        read_only_fields = ["id", "phone_number", "role", "is_verified"]

    def get_vehicles(self, obj):
        vehicles = Vehicle.objects.filter(owner=obj).select_related("make", "model")
        return VehicleSerializer(vehicles, many=True).data


class DriverProfileView(generics.RetrieveUpdateAPIView):
    """GET /users/me — GET or PUT profile."""

    from apps.users.serializers import ProfileSerializer
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class DriverSettingsView(APIView):
    """GET/PATCH /users/me/settings — View or update app settings."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return success_response(data={
            "language": user.language,
            "push_notifications": user.push_notifications,
        })

    def patch(self, request):
        user = request.user
        language = request.data.get("language")
        push_notifications = request.data.get("push_notifications")

        if language is not None:
            if language not in dict(User.Language.choices):
                return error_response(
                    "Invalid language. Use 'EN' or 'AM'.",
                    error_code="VALIDATION_ERROR",
                )
            user.language = language

        if push_notifications is not None:
            user.push_notifications = push_notifications

        user.save(update_fields=["language", "push_notifications", "updated_at"])
        return success_response(
            message="Settings updated.",
            data={
                "language": user.language,
                "push_notifications": user.push_notifications,
            },
        )





# ══════════════════════════════════════════════════════════════════
# 5. VEHICLE MANAGEMENT
# ══════════════════════════════════════════════════════════════════


class VehicleSerializer(serializers.ModelSerializer):
    make = serializers.SerializerMethodField()
    model = serializers.SerializerMethodField()
    make_id = serializers.IntegerField(write_only=True, required=False)
    model_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = Vehicle
        fields = [
            "id", "make", "make_id", "model", "model_id",
            "year", "plate_number", "last_inspection_date",
        ]
        read_only_fields = ["id"]

    def get_make(self, obj):
        if obj.make:
            return {"id": obj.make.id, "name": obj.make.name}
        return None

    def get_model(self, obj):
        if obj.model:
            return {"id": obj.model.id, "name": obj.model.name}
        return None


class VehicleListCreateView(generics.ListCreateAPIView):
    """
    GET /vehicles — List user's vehicles.
    POST /vehicles — Add new vehicle.
    """

    serializer_class = VehicleSerializer
    permission_classes = [IsAuthenticated, IsDriver]
    pagination_class = None

    def get_queryset(self):
        return Vehicle.objects.filter(
            owner=self.request.user,
        ).select_related("make", "model")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class VehicleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    PUT /vehicles/{id} — Edit vehicle.
    DELETE /vehicles/{id} — Delete vehicle.
    """

    serializer_class = VehicleSerializer
    permission_classes = [IsAuthenticated, IsDriver]

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.request.user)


# ══════════════════════════════════════════════════════════════════
# 6. SERVICE DISCOVERY (PROVIDERS)
# ══════════════════════════════════════════════════════════════════


class NearbyProvidersView(APIView):
    """
    GET /providers/nearby — Discover providers with comprehensive filters.

    All filters are optional. When radius_km is omitted, ALL approved
    providers with a location are returned, sorted by distance.

    Query params:
      lat (required), lng (required),
      radius_km, is_online, service_type_id, min_rating,
      is_verified, search, sort_by (distance|rating|name), limit
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # --- Parse coordinates ---
        try:
            lat = float(request.query_params.get("lat", 0))
            lng = float(request.query_params.get("lng", 0))
        except (ValueError, TypeError):
            return error_response("Invalid coordinates.", error_code="VALIDATION_ERROR")

        if lat == 0 or lng == 0:
            return error_response(
                "lat and lng are required.", error_code="VALIDATION_ERROR",
            )

        from apps.core.validators import validate_ethiopia_coordinates
        try:
            validate_ethiopia_coordinates(lat, lng)
        except Exception as e:
            return error_response(str(e), error_code="VALIDATION_ERROR")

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
                return error_response("Invalid radius_km.", error_code="VALIDATION_ERROR")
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

        # --- Optional service_type_id filter ---
        service_type_id = request.query_params.get("service_type_id")
        if service_type_id:
            providers = providers.filter(service_categories__id=service_type_id)

        # --- Optional min_rating filter ---
        min_rating_raw = request.query_params.get("min_rating")
        if min_rating_raw is not None:
            try:
                min_rating = float(min_rating_raw)
            except (ValueError, TypeError):
                return error_response("Invalid min_rating.", error_code="VALIDATION_ERROR")
            providers = providers.filter(rating_avg__gte=min_rating)

        # --- Optional is_verified filter ---
        is_verified_raw = request.query_params.get("is_verified")
        if is_verified_raw is not None:
            if is_verified_raw.lower() in ("true", "1", "yes"):
                providers = providers.filter(is_verified=True)

        # --- Optional search filter ---
        search = request.query_params.get("search", "").strip()
        if search:
            from django.db.models import Q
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
            limit = min(max(limit, 1), 100)  # clamp 1-100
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


class ProviderDetailView(APIView):
    """GET /providers/{id} — Full provider profile with pricing."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            user = User.objects.get(pk=pk, role=User.Role.SERVICE_PROVIDER)
            profile = user.provider_profile
        except (User.DoesNotExist, ProviderProfile.DoesNotExist):
            return error_response(
                "Provider not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        prices = CommonIssuePrice.objects.filter(provider=user)
        price_list = [
            {"issue": p.issue_name, "price_etb": float(p.price)}
            for p in prices
        ]

        data = {
            "provider_id": user.id,
            "name": profile.business_name or user.full_name,
            "phone_number": user.phone_number,
            "address": profile.address,
            "rating": float(profile.rating_avg),
            "review_count": profile.rating_count,
            "is_verified": profile.is_verified,
            "is_online": profile.is_online,
            "specialties": profile.service_specializations or [],
            "service_categories": list(
                profile.service_categories.values("id", "name"),
            ),
            "working_hours": profile.working_hours,
            "common_issue_prices": price_list,
        }

        return success_response(data=data)


class ProviderSparePartsView(generics.ListAPIView):
    """GET /providers/{id}/spare-parts — Browse spare parts."""

    permission_classes = [IsAuthenticated]

    class SparePartSerializer(serializers.ModelSerializer):
        category = serializers.CharField(source="category.name", default="")
        is_in_stock = serializers.BooleanField(source="is_available", read_only=True)
        available_quantity = serializers.IntegerField(read_only=True)

        class Meta:
            model = SparePart
            fields = ["id", "name", "category", "price", "is_in_stock", "available_quantity", "description"]

    serializer_class = SparePartSerializer

    def get_queryset(self):
        qs = SparePart.objects.filter(
            provider_id=self.kwargs["pk"],
        ).select_related("category")

        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__name__icontains=category)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search)

        return qs


# ══════════════════════════════════════════════════════════════════
# 7. REQUESTS & APPOINTMENTS (UNIFIED)
# ══════════════════════════════════════════════════════════════════


class RequestCreateSerializer(serializers.Serializer):
    """Serializer for POST /requests."""

    provider_id = serializers.IntegerField(required=False, allow_null=True)
    service_type_id = serializers.IntegerField()
    vehicle_id = serializers.IntegerField(required=False)
    description = serializers.CharField(required=False, default="")
    location = serializers.DictField(required=False)
    photo_url = serializers.URLField(required=False, default="")
    is_scheduled = serializers.BooleanField(default=False)
    scheduled_time = serializers.DateTimeField(required=False, allow_null=True)


class RequestListSerializer(serializers.ModelSerializer):
    """Serializer for GET /requests."""

    request_id = serializers.IntegerField(source="id")
    provider = serializers.SerializerMethodField()
    service_type = serializers.SerializerMethodField()
    vehicle = serializers.SerializerMethodField()
    total_collected = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True, allow_null=True)
    total_amount = serializers.SerializerMethodField()
    quote = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRequest
        fields = [
            "request_id", "status", "provider", "service_type", "vehicle",
            "description", "photo_url", "incident_address",
            "is_scheduled", "scheduled_time",
            "created_at", "accepted_at", "completed_at", "cancelled_at",
            "total_collected", "total_amount", "quote", "payment",
        ]

    def get_total_amount(self, obj):
        """Return total_collected if set, else fall back to approved/finalized quote total."""
        if obj.total_collected:
            return float(obj.total_collected)
        quote = obj.quotes.filter(
            status__in=["APPROVED", "FINALIZED", "SENT"]
        ).order_by("-created_at").first()
        if quote:
            return float(quote.total_amount)
        return 0.0

    def get_quote(self, obj):
        quote = obj.quotes.filter(
            status__in=["SENT", "APPROVED", "REJECTED", "REVISED", "FINALIZED"]
        ).prefetch_related("items").order_by("-created_at").first()
        if quote:
            return {
                "id": quote.id,
                "status": quote.status,
                "total_amount": float(quote.total_amount),
                "notes": quote.notes,
                "items": [
                    {
                        "id": item.id,
                        "item_type": item.item_type,
                        "description": item.description,
                        "quantity": item.quantity,
                        "unit_price": float(item.unit_price),
                        "line_total": float(item.line_total),
                    }
                    for item in quote.items.all()
                ],
            }
        return None

    def get_payment(self, obj):
        try:
            p = obj.payment
            return {"status": p.status, "amount": float(p.amount)}
        except Exception:
            return None

    def get_provider(self, obj):
        if obj.provider:
            from apps.users.serializers import ProviderPublicSerializer
            return ProviderPublicSerializer(obj.provider).data
        return None

    def get_service_type(self, obj):
        if obj.category:
            return {"id": obj.category.id, "name": obj.category.name}
        return None

    def get_vehicle(self, obj):
        if obj.vehicle:
            return VehicleSerializer(obj.vehicle).data
        return None


class RequestListCreateView(APIView):
    """
    GET /requests — List requests (with status_group filter).
    POST /requests — Submit a new request.
    """

    permission_classes = [IsAuthenticated, IsDriver]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        status_group = request.query_params.get("status_group", "active")

        qs = ServiceRequest.objects.filter(
            driver=request.user,
        ).select_related("provider", "category", "vehicle")

        if status_group == "active":
            qs = qs.filter(status__in=ServiceRequest.ACTIVE_STATUSES)
        elif status_group == "history":
            qs = qs.filter(status__in=ServiceRequest.HISTORY_STATUSES)
        elif status_group == "scheduled":
            qs = qs.filter(
                is_scheduled=True,
                status__in=ServiceRequest.ACTIVE_STATUSES,
            ).order_by("scheduled_time")

        serializer = RequestListSerializer(qs, many=True)
        return success_response(data=serializer.data)

    def post(self, request):
        ser = RequestCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        # Validate service_type_id exists
        from apps.services.models import ServiceCategory
        if not ServiceCategory.objects.filter(id=data["service_type_id"], is_active=True).exists():
            return error_response(
                "Invalid service_type_id. Category not found.",
                error_code="VALIDATION_ERROR",
            )

        # Validate vehicle_id belongs to user (if provided)
        if data.get("vehicle_id"):
            if not Vehicle.objects.filter(id=data["vehicle_id"], owner=request.user).exists():
                return error_response(
                    "Vehicle not found or does not belong to you.",
                    error_code="VALIDATION_ERROR",
                )

        provider = None
        if "provider_id" in data and data["provider_id"]:
            # Validate specific provider
            try:
                provider = User.objects.get(
                    pk=data["provider_id"], role=User.Role.SERVICE_PROVIDER,
                )
                if not data.get("is_scheduled") and not getattr(provider.provider_profile, "is_online", False):
                    return error_response(
                        "Provider is currently offline.",
                        error_code="PROVIDER_OFFLINE",
                    )
            except User.DoesNotExist:
                return error_response("Provider not found.", error_code="NOT_FOUND",
                                      status=status.HTTP_404_NOT_FOUND)

        # Validate scheduled time and provider availability
        if data.get("is_scheduled") and data.get("scheduled_time"):
            if data["scheduled_time"] < timezone.now() + timedelta(hours=2):
                return error_response(
                    "Scheduled time must be at least 2 hours from now.",
                    error_code="INVALID_SCHEDULE_TIME",
                )

            # Check provider availability if a specific provider is selected
            if provider:
                from apps.provider.models import (
                    ProviderAvailability,
                    ProviderUnavailability,
                )
                sched = data["scheduled_time"]
                day_of_week = sched.weekday()  # 0=Mon

                # Check for one-off unavailability
                if ProviderUnavailability.objects.filter(
                    provider=provider, date=sched.date(),
                ).exists():
                    return error_response(
                        "Provider is unavailable on the selected date.",
                        error_code="PROVIDER_UNAVAILABLE",
                    )

                # Check weekly availability slots
                has_config = ProviderAvailability.objects.filter(provider=provider).exists()
                if has_config:
                    slot = ProviderAvailability.objects.filter(
                        provider=provider,
                        day_of_week=day_of_week,
                        is_available=True,
                        open_time__lte=sched.time(),
                        close_time__gte=sched.time(),
                    ).first()

                    if not slot:
                        return error_response(
                            "Provider is not available at the selected time.",
                            error_code="PROVIDER_UNAVAILABLE",
                        )

                # Check concurrent job limit
                concurrent_jobs = ServiceRequest.objects.filter(
                    provider=provider,
                    is_scheduled=True,
                    scheduled_time__date=sched.date(),
                    status__in=ServiceRequest.ACTIVE_STATUSES,
                ).count()
                max_jobs = slot.max_concurrent_jobs if has_config and slot else 1
                if concurrent_jobs >= max_jobs:
                    return error_response(
                        "Provider has reached the maximum number of bookings for this time slot.",
                        error_code="SLOT_FULL",
                    )

        # Build request
        location = data.get("location", {})
        incident_location = None
        if location.get("lat") and location.get("lng"):
            incident_location = Point(
                float(location["lng"]), float(location["lat"]), srid=4326,
            )

        photo_url = data.get("photo_url", "")
        # Intercept native photo binary upload
        if "photo" in request.FILES:
            from apps.core.s3_utils import upload_file_to_s3
            res = upload_file_to_s3(request.FILES["photo"], "requests")
            if res:
                photo_url = res["file_url"]

        try:
            service_request = ServiceRequest.objects.create(
                driver=request.user,
                provider=provider,
                category_id=data["service_type_id"],
                vehicle_id=data.get("vehicle_id"),
                description=data.get("description", ""),
                photo_url=photo_url,
                incident_location=incident_location,
                incident_address=location.get("address", ""),
                is_scheduled=data.get("is_scheduled", False),
                scheduled_time=data.get("scheduled_time"),
                status=ServiceRequest.Status.PENDING,
            )
        except Exception as e:
            return error_response(str(e), error_code="BAD_REQUEST")

        # Dispatch logic (separate try/except — broker failures must not block 201)
        try:
            if provider:
                from apps.dispatch.tasks import notify_providers
                notify_providers.delay(service_request.id, [provider.id])
            else:
                from apps.dispatch.tasks import find_nearby_providers
                find_nearby_providers.delay(service_request.id)
        except Exception as e:
            logger.warning("Celery dispatch failed for request %s: %s", service_request.id, e)

        return success_response(
            data={
                "request_id": service_request.id,
                "status": service_request.status,
            },
            status=status.HTTP_201_CREATED,
        )


class RequestDetailView(APIView):
    """GET /requests/{id} — Request detail with provider phone number."""

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request, pk):
        try:
            sr = ServiceRequest.objects.select_related(
                "provider", "category", "vehicle",
            ).get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Request not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        return success_response(data=RequestListSerializer(sr).data)


class RequestTrackingView(APIView):
    """GET /requests/{id}/tracking — Live tracking (polling)."""

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request, pk):
        try:
            sr = ServiceRequest.objects.select_related("provider").get(
                pk=pk, driver=request.user,
            )
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Request not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        allowed_tracking_statuses = [
            ServiceRequest.Status.ACCEPTED,
            ServiceRequest.Status.ON_THE_WAY,
            ServiceRequest.Status.EN_ROUTE,
            ServiceRequest.Status.ARRIVED,
            ServiceRequest.Status.DIAGNOSING,
            ServiceRequest.Status.QUOTE_PENDING,
            ServiceRequest.Status.IN_PROGRESS,
        ]
        
        if sr.status not in allowed_tracking_statuses:
            return error_response(
                "Tracking is not available for this request status.",
                error_code="BAD_REQUEST",
            )

        if getattr(sr, "is_scheduled", False):
            # Scheduled appointments (garage visits) don't need real-time GPS/ETA
            return success_response(data={"status": sr.status, "eta_minutes": None})

        # Get provider's current location
        provider_location = None
        eta = None
        if sr.provider and hasattr(sr.provider, "provider_profile"):
            profile = sr.provider.provider_profile
            if profile.location:
                provider_location = {
                    "provider_lat": profile.location.y,
                    "provider_lng": profile.location.x,
                }
                # Rough ETA estimate (1 min per km at ~60km/h)
                if sr.incident_location:
                    dist = profile.location.distance(sr.incident_location) * 100  # degrees to ~km
                    eta = max(1, int(dist))

        data = {
            "provider_lat": provider_location["provider_lat"] if provider_location else None,
            "provider_lng": provider_location["provider_lng"] if provider_location else None,
            "eta_minutes": eta,
            "status": sr.status,
        }
        return success_response(data=data)


class RequestCancelView(APIView):
    """PATCH /requests/{id}/cancel — Cancel a request."""

    permission_classes = [IsAuthenticated, IsDriver]

    def patch(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Request not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        if sr.status == ServiceRequest.Status.ON_THE_WAY:
            return error_response(
                "Cannot cancel an ongoing request.",
                error_code="CANNOT_CANCEL_ONGOING",
            )

        reason = request.data.get("reason", "")
        try:
            sr.cancellation_reason = reason
            sr.transition_to(ServiceRequest.Status.CANCELLED)
            return success_response(message="Request cancelled.")
        except Exception as e:
            return error_response(str(e), error_code="BAD_REQUEST")


class RequestRescheduleView(APIView):
    """PATCH /requests/{id}/reschedule — Reschedule an appointment."""

    permission_classes = [IsAuthenticated, IsDriver]

    def patch(self, request, pk):
        new_time = request.data.get("scheduled_time")
        if not new_time:
            return error_response(
                "scheduled_time is required.",
                error_code="VALIDATION_ERROR",
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            sr = ServiceRequest.objects.get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response("Request not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if not sr.is_scheduled:
            return error_response(
                "Only scheduled appointments can be rescheduled.",
                error_code="NOT_SCHEDULED",
            )

        if sr.status not in (
            ServiceRequest.Status.PENDING,
            ServiceRequest.Status.ACCEPTED,
        ):
            return error_response(
                "Can only reschedule pending or accepted appointments.",
                error_code="BAD_REQUEST",
            )

        from dateutil.parser import parse as parse_dt
        try:
            new_dt = parse_dt(new_time)
        except (ValueError, TypeError):
            return error_response(
                "Invalid datetime format.",
                error_code="VALIDATION_ERROR",
            )

        if new_dt < timezone.now() + timedelta(hours=2):
            return error_response(
                "Scheduled time must be at least 2 hours from now.",
                error_code="INVALID_SCHEDULE_TIME",
            )

        # Check provider availability if assigned
        if sr.provider:
            from apps.provider.models import (
                ProviderAvailability,
                ProviderUnavailability,
            )
            day_of_week = new_dt.weekday()

            if ProviderUnavailability.objects.filter(
                provider=sr.provider, date=new_dt.date(),
            ).exists():
                return error_response(
                    "Provider is unavailable on the selected date.",
                    error_code="PROVIDER_UNAVAILABLE",
                )

            slot = ProviderAvailability.objects.filter(
                provider=sr.provider,
                day_of_week=day_of_week,
                is_available=True,
                open_time__lte=new_dt.time(),
                close_time__gte=new_dt.time(),
            ).first()

            if not slot:
                return error_response(
                    "Provider is not available at the selected time.",
                    error_code="PROVIDER_UNAVAILABLE",
                )

        old_time = sr.scheduled_time
        sr.scheduled_time = new_dt
        sr.save(update_fields=["scheduled_time", "updated_at"])

        # Notify provider if assigned
        if sr.provider:
            from apps.core.push_utils import create_and_push
            from apps.notifications.models import Notification
            create_and_push(
                user=sr.provider,
                title="Appointment Rescheduled",
                body=f"Appointment #{sr.pk} rescheduled to {new_dt.strftime('%b %d, %H:%M')}.",
                notif_type=Notification.Type.REQUEST,
                related_id=sr.pk,
                related_type="service_request",
            )

        return success_response(
            message="Appointment rescheduled.",
            data={
                "request_id": sr.pk,
                "old_time": str(old_time) if old_time else None,
                "new_time": str(sr.scheduled_time),
            },
        )


class RequestRebookView(APIView):
    """POST /requests/{id}/rebook — Rebook with a new provider."""

    permission_classes = [IsAuthenticated, IsDriver]

    def post(self, request, pk):
        try:
            original = ServiceRequest.objects.get(pk=pk, driver=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Request not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        if original.status not in [
            ServiceRequest.Status.CANCELLED,
            ServiceRequest.Status.REJECTED,
        ]:
            return error_response(
                "Can only rebook cancelled or rejected requests.",
                error_code="BAD_REQUEST",
            )

        new_provider_id = request.data.get("new_provider_id")
        if not new_provider_id:
            return error_response(
                "new_provider_id is required.", error_code="VALIDATION_ERROR",
            )

        try:
            new_provider = User.objects.get(
                pk=new_provider_id, role=User.Role.SERVICE_PROVIDER,
            )
        except User.DoesNotExist:
            return error_response(
                "Provider not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        new_request = ServiceRequest.objects.create(
            driver=request.user,
            provider=new_provider,
            category=original.category,
            vehicle=original.vehicle,
            description=original.description,
            photo_url=original.photo_url,
            incident_location=original.incident_location,
            incident_address=original.incident_address,
            is_scheduled=original.is_scheduled,
            scheduled_time=original.scheduled_time,
            status=ServiceRequest.Status.PENDING,
        )

        return success_response(
            data={
                "request_id": new_request.id,
                "status": new_request.status,
            },
            status=status.HTTP_201_CREATED,
        )


# ══════════════════════════════════════════════════════════════════
# 8. AI TROUBLESHOOTING — handled entirely on the frontend
# ══════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════
# 9. FAVORITES
# ══════════════════════════════════════════════════════════════════


class FavoriteListCreateView(APIView):
    """
    GET /favorites — List favorite providers.
    POST /favorites — Add provider to favorites.
    """

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request):
        favorites = FavoriteProvider.objects.filter(
            driver=request.user,
        ).select_related("provider", "provider__provider_profile")

        data = []
        for fav in favorites:
            profile = getattr(fav.provider, "provider_profile", None)
            data.append({
                "provider_id": fav.provider.id,
                "name": profile.business_name if profile else fav.provider.full_name,
                "rating": float(profile.rating_avg) if profile else 0,
                "is_verified": profile.is_verified if profile else False,
            })

        return success_response(data=data)

    def post(self, request):
        provider_id = request.data.get("provider_id")
        if not provider_id:
            return error_response("provider_id is required.", error_code="VALIDATION_ERROR")

        try:
            provider = User.objects.get(pk=provider_id, role=User.Role.SERVICE_PROVIDER)
        except User.DoesNotExist:
            return error_response(
                "Provider not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        _, created = FavoriteProvider.objects.get_or_create(
            driver=request.user, provider=provider,
        )

        if not created:
            return error_response(
                "Provider is already in favorites.", error_code="CONFLICT",
                status=status.HTTP_409_CONFLICT,
            )

        return success_response(
            message="Provider added to favorites.",
            status=status.HTTP_201_CREATED,
        )


class FavoriteDeleteView(APIView):
    """DELETE /favorites/{provider_id} — Remove from favorites."""

    permission_classes = [IsAuthenticated, IsDriver]

    def delete(self, request, provider_id):
        deleted, _ = FavoriteProvider.objects.filter(
            driver=request.user, provider_id=provider_id,
        ).delete()

        if not deleted:
            return error_response(
                "Favorite not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        return success_response(message="Removed from favorites.")


# ══════════════════════════════════════════════════════════════════
# 10. REVIEWS
# ══════════════════════════════════════════════════════════════════


class RequestReviewView(APIView):
    """POST /requests/{id}/reviews — Submit a review."""

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request, pk):
        try:
            review = Review.objects.get(service_request_id=pk)
            from apps.services.serializers import ReviewSerializer
            return success_response(
                "Review retrieved.",
                ReviewSerializer(review).data,
            )
        except Review.DoesNotExist:
            return error_response(
                "Review not found.", 
                error_code="REVIEW_NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND
            )

    def post(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(
                pk=pk, driver=request.user,
                status=ServiceRequest.Status.COMPLETED,
            )
        except ServiceRequest.DoesNotExist:
            return error_response(
                "Completed request not found.",
                error_code="REQUEST_NOT_COMPLETED",
                status=status.HTTP_400_BAD_REQUEST,
            )

        if hasattr(sr, "review"):
            return error_response(
                "This request has already been reviewed.",
                error_code="REVIEW_ALREADY_EXISTS",
                status=status.HTTP_409_CONFLICT,
            )

        rating = request.data.get("rating")
        tags = request.data.get("tags", [])
        comment = request.data.get("comment", "")

        if not rating or not (1 <= int(rating) <= 5):
            return error_response(
                "Rating must be between 1 and 5.",
                error_code="VALIDATION_ERROR",
            )

        review = Review.objects.create(
            service_request=sr,
            driver=request.user,
            provider=sr.provider,
            rating=int(rating),
            tags=tags,
            comment=comment,
        )

        # Notify provider about the new review
        create_and_push(
            user=sr.provider,
            title="New Review Received",
            body=f"{request.user.full_name} left a {rating}-star review.",
            notif_type=Notification.Type.REVIEW,
            related_id=review.id,
            related_type="review",
        )

        return success_response(
            message="Review submitted.",
            data={
                "id": review.id,
                "rating": review.rating,
                "tags": review.tags,
                "comment": review.comment,
            },
            status=status.HTTP_201_CREATED,
        )


# ══════════════════════════════════════════════════════════════════
# 11. NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id", "title", "message", "notification_type",
            "is_read", "related_object_id", "related_object_type",
            "created_at",
        ]
        read_only_fields = fields


class NotificationListView(generics.ListAPIView):
    """GET /notifications — List notifications."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


class MarkNotificationReadView(APIView):
    """PATCH /notifications/{id}/read — Mark single notification as read."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            notification = Notification.objects.get(pk=pk, user=request.user)
            notification.is_read = True
            notification.save(update_fields=["is_read"])
            return success_response(message="Notification marked as read.")
        except Notification.DoesNotExist:
            return error_response(
                "Notification not found.", error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )


class MarkAllNotificationsReadView(APIView):
    """PATCH /notifications/read-all — Mark all notifications as read."""

    permission_classes = [IsAuthenticated]

    def patch(self, request):
        count = Notification.objects.filter(
            user=request.user, is_read=False,
        ).update(is_read=True)
        return success_response(message=f"{count} notifications marked as read.")


# ══════════════════════════════════════════════════════════════════
# 12. UTILITIES
# ══════════════════════════════════════════════════════════════════


class PresignedUploadURLView(APIView):
    """POST /utils/upload-url — Get presigned S3 upload URL."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        file_name = request.data.get("file_name", "")
        content_type = request.data.get("content_type", "image/jpeg")

        if not file_name:
            return error_response(
                "file_name is required.", error_code="VALIDATION_ERROR",
            )

        from apps.core.s3_utils import generate_presigned_put_url
        presigned = generate_presigned_put_url(file_name, content_type)

        if not presigned:
            return error_response(
                "Could not generate upload URL.",
                error_code="S3_ERROR",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return success_response(data=presigned)


class DirectUploadView(APIView):
    """POST /utils/upload — Upload a file directly to S3 (multipart/form-data)."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return error_response("No file provided.", error_code="VALIDATION_ERROR")

        from apps.core.s3_utils import MAX_UPLOAD_SIZE, ALLOWED_CONTENT_TYPES, upload_file_to_s3

        if file_obj.size > MAX_UPLOAD_SIZE:
            return error_response(
                f"File too large. Maximum size is {MAX_UPLOAD_SIZE // (1024*1024)}MB.",
                error_code="VALIDATION_ERROR",
            )

        if file_obj.content_type not in ALLOWED_CONTENT_TYPES:
            return error_response(
                f"Unsupported file type '{file_obj.content_type}'. Allowed: JPEG, PNG, WebP, GIF, PDF.",
                error_code="VALIDATION_ERROR",
            )

        result = upload_file_to_s3(file_obj, folder="driver-uploads")
        if not result:
            return error_response(
                "Upload failed. Please try again.",
                error_code="S3_ERROR",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return success_response(data=result)



# ══════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════


def _serialize_driver_user(user):
    """Serialize a driver user for auth responses."""
    data = {
        "id": user.id,
        "phone_number": user.phone_number,
        "full_name": user.full_name,
        "role": user.role,
        "is_verified": user.is_verified,
        "language": user.language,
    }

    # Add vehicles
    vehicles = Vehicle.objects.filter(owner=user).select_related("make", "model")
    if vehicles.exists():
        data["vehicles"] = VehicleSerializer(vehicles, many=True).data

    return data


# ══════════════════════════════════════════════════════════════════
# 13. DRIVER PAYMENTS (CHAPA)
# ══════════════════════════════════════════════════════════════════


class InitiateChapaPaymentView(APIView):
    """POST /requests/{id}/pay/chapa — Start Chapa payment."""

    permission_classes = [IsAuthenticated, IsDriver]

    def post(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(
                pk=pk, driver=request.user,
                status=ServiceRequest.Status.COMPLETED,
            )
        except ServiceRequest.DoesNotExist:
            return error_response("Completed request not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        try:
            if sr.payment.status == DriverPayment.Status.COMPLETED:
                return error_response("Payment already completed.", error_code="CONFLICT",
                                      status=status.HTTP_409_CONFLICT)
        except Exception:
            pass

        amount = request.data.get("amount")
        if not amount:
            # Fall back to total_collected if set
            amount = sr.total_collected
        if not amount:
            # Fall back to approved/finalized quote total (includes all parts + labor)
            approved_quote = sr.quotes.filter(
                status__in=["APPROVED", "FINALIZED"]
            ).order_by("-created_at").first()
            if approved_quote:
                amount = approved_quote.total_amount
        if not amount:
            return error_response("amount is required.", error_code="VALIDATION_ERROR")

        from apps.core.chapa_utils import generate_tx_ref, initialize_payment

        tx_ref = generate_tx_ref(prefix="RHDRV")
        callback_url = request.data.get(
            "callback_url",
            f"{settings.BASE_URL}/api/v1/webhooks/chapa"
        )
        return_url = request.data.get("return_url", f"{settings.BASE_URL}/payment/complete")

        import re

        # generate a consistent fake email from the user's name + phone
        _raw_name = request.user.full_name.lower().replace(" ", "") if request.user.full_name else "driver"
        # Sanitize name to ONLY allow alphanumeric ascii chars (strips Amharic, special symbols, etc.)
        _raw_name = re.sub(r'[^a-z0-9]', '', _raw_name)
        if not _raw_name:
            _raw_name = f"driver{request.user.id}"
            
        _phone_suffix = (request.user.phone_number or "")[-5:].replace("+", "")
        
        _db_email = request.user.email
        _auto_email = _db_email if _db_email and "@" in _db_email else f"{_raw_name}{_phone_suffix}@gmail.com"

        first_name = request.user.full_name.split()[0] if request.user.full_name else "Road"
        last_name = " ".join(request.user.full_name.split()[1:]) if request.user.full_name and len(request.user.full_name.split()) > 1 else "Hero"

        result = initialize_payment(
            amount=float(amount),
            tx_ref=tx_ref,
            callback_url=callback_url,
            return_url=return_url,
            first_name=first_name,
            last_name=last_name,
            email=_auto_email,
            phone_number=request.user.phone_number or "+251900000000",
            title=f"Payment for Service #{sr.id}",
            description=sr.category.name if sr.category else "Service Payment",
        )

        if not result:
            return error_response(
                "Could not initialize payment. Please try again.",
                error_code="PAYMENT_INIT_FAILED",
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Create/update payment record
        payment, _ = DriverPayment.objects.update_or_create(
            service_request=sr,
            defaults={
                "driver": request.user,
                "provider": sr.provider,
                "amount": amount,
                "method": DriverPayment.Method.CHAPA,
                "status": DriverPayment.Status.PENDING,
                "chapa_tx_ref": tx_ref,
                "chapa_checkout_url": result["checkout_url"],
            },
        )

        return success_response(
            data={
                "checkout_url": result["checkout_url"],
                "tx_ref": tx_ref,
                "payment_id": payment.id,
            },
            status=status.HTTP_201_CREATED,
        )


class ConfirmManualPaymentView(APIView):
    """POST /requests/{id}/pay/manual — Confirm manual/cash payment."""

    permission_classes = [IsAuthenticated, IsDriver]

    def post(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(
                pk=pk, driver=request.user,
                status=ServiceRequest.Status.COMPLETED,
            )
        except ServiceRequest.DoesNotExist:
            return error_response("Completed request not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        try:
            if sr.payment.status == DriverPayment.Status.COMPLETED:
                return error_response("Payment already completed.", error_code="CONFLICT",
                                      status=status.HTTP_409_CONFLICT)
        except Exception:
            pass

        amount = request.data.get("amount") or sr.total_collected
        if not amount:
            approved_quote = sr.quotes.filter(
                status__in=["APPROVED", "FINALIZED"]
            ).order_by("-created_at").first()
            if approved_quote:
                amount = approved_quote.total_amount
        if not amount:
            return error_response("amount is required.", error_code="VALIDATION_ERROR")

        payment, _ = DriverPayment.objects.update_or_create(
            service_request=sr,
            defaults={
                "driver": request.user,
                "provider": sr.provider,
                "amount": amount,
                "method": DriverPayment.Method.MANUAL,
                "status": DriverPayment.Status.COMPLETED,
            },
        )

        # Notify provider
        create_and_push(
            user=sr.provider,
            title="Payment Confirmed",
            body=f"{request.user.full_name} confirmed a manual payment of {amount} ETB.",
            notif_type=Notification.Type.PAYMENT,
            related_id=sr.id,
            related_type="service_request",
        )

        return success_response(
            message="Manual payment confirmed.",
            data={"payment_id": payment.id, "status": payment.status},
        )


class ChapaWebhookView(APIView):
    """
    POST /webhooks/chapa — Chapa payment callback.
    Called by Chapa when payment status changes.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        import hashlib
        import hmac as hmac_lib

        webhook_secret = getattr(settings, "CHAPA_WEBHOOK_SECRET", "")
        if webhook_secret:
            signature = request.headers.get("Chapa-Signature", "")
            raw_body = request.body
            expected = hmac_lib.new(
                webhook_secret.encode("utf-8"),
                raw_body,
                hashlib.sha256,
            ).hexdigest()
            if not hmac_lib.compare_digest(signature, expected):
                logger.warning("Chapa webhook: invalid signature rejected.")
                return error_response(
                    "Invalid signature.",
                    error_code="FORBIDDEN",
                    status=status.HTTP_403_FORBIDDEN,
                )

        tx_ref = request.data.get("tx_ref", "") or request.data.get("trx_ref", "")
        chapa_status = request.data.get("status", "").lower()

        if not tx_ref:
            return error_response("Missing tx_ref.", error_code="VALIDATION_ERROR")

        try:
            payment = DriverPayment.objects.select_related(
                "service_request", "driver", "provider",
            ).get(chapa_tx_ref=tx_ref)
        except DriverPayment.DoesNotExist:
            return error_response("Payment not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        # Verify with Chapa API
        from apps.core.chapa_utils import verify_payment
        verification = verify_payment(tx_ref)

        if verification and chapa_status == "success":
            payment.status = DriverPayment.Status.COMPLETED
            payment.chapa_response = verification
            payment.save(update_fields=["status", "chapa_response", "updated_at"])

            # Notify both parties
            create_and_push(
                user=payment.driver,
                title="Payment Successful",
                body=f"Your payment of {payment.amount} ETB has been processed.",
                notif_type=Notification.Type.PAYMENT,
                related_id=payment.service_request_id,
                related_type="service_request",
            )
            create_and_push(
                user=payment.provider,
                title="Payment Received",
                body=f"Payment of {payment.amount} ETB received from {payment.driver.full_name}.",
                notif_type=Notification.Type.PAYMENT,
                related_id=payment.service_request_id,
                related_type="service_request",
            )
        else:
            payment.status = DriverPayment.Status.FAILED
            payment.chapa_response = request.data
            payment.save(update_fields=["status", "chapa_response", "updated_at"])

            create_and_push(
                user=payment.driver,
                title="Payment Failed",
                body="Your payment could not be processed. Please try again.",
                notif_type=Notification.Type.PAYMENT,
                related_id=payment.service_request_id,
                related_type="service_request",
            )

        return success_response(message="Webhook processed.")


# ══════════════════════════════════════════════════════════════════
# 14. DRIVER SUPPORT & DISPUTE THREADS
# ══════════════════════════════════════════════════════════════════


class DriverSupportThreadListCreateView(APIView):
    """
    GET /support/threads — List driver's support/dispute threads.
    POST /support/threads — Open a new thread.
    """

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request):
        from django.db.models import Q
        threads = SupportThread.objects.filter(
            Q(initiator=request.user) | Q(participant=request.user)
        ).select_related("initiator", "participant", "related_job")

        status_filter = request.query_params.get("status")
        if status_filter:
            threads = threads.filter(status=status_filter.upper())

        data = []
        for t in threads[:50]:
            other = t.participant if t.initiator == request.user else t.initiator
            last_msg = t.messages.order_by("-created_at").first()
            data.append({
                "id": t.id,
                "thread_type": t.thread_type,
                "status": t.status,
                "subject": t.subject,
                "other_party": {
                    "id": other.id,
                    "name": other.full_name,
                    "role": other.role,
                },
                "related_job_id": t.related_job_id,
                "last_message": last_msg.content[:100] if last_msg else None,
                "last_message_at": last_msg.created_at if last_msg else t.created_at,
                "created_at": t.created_at,
            })

        return success_response(data=data)

    def post(self, request):
        participant_id = request.data.get("participant_id")
        thread_type = request.data.get("thread_type", "SUPPORT").upper()
        subject = request.data.get("subject", "")
        related_job_id = request.data.get("related_job_id")
        initial_message = request.data.get("message", "")

        if not participant_id:
            return error_response("participant_id is required.", error_code="VALIDATION_ERROR")

        try:
            participant = User.objects.get(pk=participant_id)
        except User.DoesNotExist:
            return error_response("Participant not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        related_job = None
        if related_job_id:
            try:
                related_job = ServiceRequest.objects.get(pk=related_job_id)
            except ServiceRequest.DoesNotExist:
                pass

        thread = SupportThread.objects.create(
            thread_type=thread_type,
            initiator=request.user,
            participant=participant,
            related_job=related_job,
            subject=subject,
        )

        if initial_message:
            SupportMessage.objects.create(
                thread=thread,
                sender=request.user,
                content=initial_message,
            )

        notif_type = (
            Notification.Type.DISPUTE
            if thread_type == "DISPUTE"
            else Notification.Type.CHAT
        )
        create_and_push(
            user=participant,
            title=f"New {'Dispute' if thread_type == 'DISPUTE' else 'Support'} Thread",
            body=subject or f"{request.user.full_name} opened a conversation.",
            notif_type=notif_type,
            related_id=thread.id,
            related_type="support_thread",
        )

        return success_response(
            message="Thread created.",
            data={"thread_id": thread.id},
            status=status.HTTP_201_CREATED,
        )


class DriverSupportMessageListCreateView(APIView):
    """
    GET /support/threads/{id}/messages — Get messages.
    POST /support/threads/{id}/messages — Send a message.
    """

    permission_classes = [IsAuthenticated, IsDriver]

    def get(self, request, thread_id):
        try:
            thread = SupportThread.objects.get(pk=thread_id)
        except SupportThread.DoesNotExist:
            return error_response("Thread not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if request.user not in (thread.initiator, thread.participant):
            return error_response("Access denied.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        messages = thread.messages.select_related("sender").order_by("created_at")
        data = [
            {
                "id": m.id,
                "sender": {"id": m.sender_id, "name": m.sender.full_name, "role": m.sender.role},
                "content": m.content,
                "attachment_url": m.attachment_url,
                "created_at": m.created_at,
            }
            for m in messages
        ]

        return success_response(data={
            "thread_id": thread.id,
            "thread_type": thread.thread_type,
            "status": thread.status,
            "subject": thread.subject,
            "messages": data,
        })

    def post(self, request, thread_id):
        try:
            thread = SupportThread.objects.get(pk=thread_id)
        except SupportThread.DoesNotExist:
            return error_response("Thread not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if request.user not in (thread.initiator, thread.participant):
            return error_response("Access denied.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        if thread.status == SupportThread.ThreadStatus.CLOSED:
            return error_response("Thread is closed.", error_code="BAD_REQUEST")

        content = request.data.get("content", "").strip()
        if not content:
            return error_response("Message content is required.", error_code="VALIDATION_ERROR")

        msg = SupportMessage.objects.create(
            thread=thread,
            sender=request.user,
            content=content,
            attachment_url=request.data.get("attachment_url", ""),
        )

        thread.save(update_fields=["updated_at"])

        recipient = (
            thread.participant if request.user == thread.initiator
            else thread.initiator
        )
        create_and_push(
            user=recipient,
            title=f"New message from {request.user.full_name}",
            body=content[:100],
            notif_type=Notification.Type.CHAT,
            related_id=thread.id,
            related_type="support_thread",
        )

        return success_response(
            message="Message sent.",
            data={"message_id": msg.id},
            status=status.HTTP_201_CREATED,
        )

