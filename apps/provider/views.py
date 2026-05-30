"""
Provider Web App views — all provider-facing API endpoints.

Implements the Provider Web App API Specification v1.0.
All endpoints mounted under /api/v1/provider/.
"""

import csv
import io
import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import Avg, Count, Sum, Q
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.permissions import IsVerifiedProvider, IsProviderOrTechnician
from apps.core.response import success_response, error_response
from apps.core.push_utils import send_push_notification
from apps.core.notification_utils import create_and_push
from apps.inventory.models import SparePart, SparePartCategory
from apps.notifications.models import Notification
from apps.services.models import Review, ServiceCategory, ServiceRequest
from apps.subscriptions.models import PaymentRecord, SubscriptionPlan
from apps.users.models import ProviderProfile, User

from .models import (
    ChatMessage, ProviderService, RevenueTransaction, Technician,
    SupportThread, SupportMessage, ServiceQuote, ServiceQuoteItem,
)

logger = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────

def _get_account_status(profile):
    """Derive the provider's account_status string."""
    if profile.verification_status == ProviderProfile.VerificationStatus.REJECTED:
        return "REJECTED"
    if profile.verification_status == ProviderProfile.VerificationStatus.PENDING:
        return "PENDING"
    if profile.verification_status == ProviderProfile.VerificationStatus.SUSPENDED:
        return "SUSPENDED"
    # At this point, verification_status is APPROVED
    if profile.subscription_status == ProviderProfile.SubscriptionStatus.TRIAL:
        return "TRIAL"
    if profile.subscription_status == ProviderProfile.SubscriptionStatus.EXPIRED:
        return "EXPIRED"
    if profile.subscription_status == ProviderProfile.SubscriptionStatus.ACTIVE:
        return "ACTIVE"
    # Approved but no subscription yet (e.g. NONE or PENDING_RENEWAL)
    return "APPROVED"


def _is_subscription_active(profile):
    """Check if provider has an active subscription or trial."""
    if profile.subscription_status in (
        ProviderProfile.SubscriptionStatus.ACTIVE,
        ProviderProfile.SubscriptionStatus.TRIAL,
    ):
        if profile.subscription_end_date and profile.subscription_end_date < timezone.now():
            profile.subscription_status = ProviderProfile.SubscriptionStatus.EXPIRED
            profile.save(update_fields=["subscription_status"])
            return False
        return True
    return False


# ══════════════════════════════════════════════════════════════════
# 2. AUTH & ONBOARDING
# ══════════════════════════════════════════════════════════════════


class ProviderRegisterView(APIView):
    """POST /auth/register — Step 1: Create provider account."""

    permission_classes = [AllowAny]

    def post(self, request):
        full_name = request.data.get("full_name", "").strip()
        phone = request.data.get("phone_number", "").strip()
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")
        service_category_ids = request.data.get("service_category_ids", [])

        if not all([full_name, phone, password]):
            return error_response(
                "full_name, phone_number, and password are required.",
                error_code="VALIDATION_ERROR",
            )

        # Validate service_category_ids if provided
        if service_category_ids:
            if not isinstance(service_category_ids, list):
                return error_response(
                    "service_category_ids must be a list of integers.",
                    error_code="VALIDATION_ERROR",
                )
            valid_ids = set(
                ServiceCategory.objects.filter(
                    id__in=service_category_ids, is_active=True,
                ).values_list("id", flat=True)
            )
            invalid_ids = set(service_category_ids) - valid_ids
            if invalid_ids:
                return error_response(
                    f"Invalid service category IDs: {list(invalid_ids)}",
                    error_code="VALIDATION_ERROR",
                )

        if User.objects.filter(phone_number=phone).exists():
            return error_response(
                "A user with this phone number already exists.",
                error_code="USER_EXISTS",
                status=status.HTTP_409_CONFLICT,
            )

        user = User.objects.create_user(
            phone_number=phone,
            full_name=full_name,
            role=User.Role.SERVICE_PROVIDER,
            password=password,
        )
        user.email = email
        user.is_verified = True  # Provider registration doesn't require OTP
        user.save(update_fields=["email", "is_verified"])

        # ProviderProfile created by signal — update onboarding step
        profile = user.provider_profile
        profile.onboarding_step = 1
        if service_category_ids:
            profile.service_categories.set(service_category_ids)
        profile.save(update_fields=["onboarding_step"])

        # Save device token if provided
        device_token = request.data.get("device_token", "").strip()
        if device_token:
            user.device_token = device_token
            user.save(update_fields=["device_token"])

        refresh = RefreshToken.for_user(user)

        from apps.users.serializers import ProfileSerializer

        return success_response(
            data={
                "token": str(refresh.access_token),
                "refresh": str(refresh),
                "account_status": "INCOMPLETE_ONBOARDING",
                "onboarding_step": 1,
                "user": ProfileSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ProviderLoginView(APIView):
    """POST /auth/login — Login with phone + password."""

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "")
        password = request.data.get("password", "")

        user = authenticate(username=phone, password=password)
        if not user or user.role != User.Role.SERVICE_PROVIDER:
            return error_response(
                "Invalid credentials.",
                error_code="UNAUTHORIZED",
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Save device token if provided
        device_token = request.data.get("device_token", "").strip()
        if device_token:
            user.device_token = device_token
            user.save(update_fields=["device_token"])

        try:
            profile = user.provider_profile
        except Exception:
            return error_response(
                "No provider profile found for this account.",
                error_code="NOT_PROVIDER",
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)

        from apps.users.serializers import ProfileSerializer

        return success_response(data={
            "token": str(refresh.access_token),
            "refresh": str(refresh),
            "account_status": _get_account_status(profile),
            "onboarding_step": profile.onboarding_step,
            "user": ProfileSerializer(user).data,
        })


class TechnicianLoginView(APIView):
    """POST /auth/tech/login — Technician login with phone + 6-digit PIN."""

    permission_classes = [AllowAny]

    def post(self, request):
        phone = request.data.get("phone_number", "").strip()
        pin = request.data.get("pin", "").strip()

        if not phone or not pin:
            return error_response(
                "phone_number and pin are required.",
                error_code="VALIDATION_ERROR",
            )

        user = authenticate(username=phone, password=pin)
        if not user or user.role != User.Role.TECHNICIAN:
            return error_response(
                "Invalid phone number or PIN.",
                error_code="UNAUTHORIZED",
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            return error_response(
                "This account has been deactivated. Contact your garage manager.",
                error_code="ACCOUNT_DISABLED",
                status=status.HTTP_403_FORBIDDEN,
            )

        # Save device token if provided (for FCM push)
        device_token = request.data.get("device_token", "").strip()
        if device_token:
            user.device_token = device_token
            user.save(update_fields=["device_token"])

        # Get the technician profile for context
        tech_profile = getattr(user, "technician_profile", None)
        provider_name = ""
        if tech_profile:
            provider_name = (
                getattr(tech_profile.provider, "provider_profile", None)
                and tech_profile.provider.provider_profile.business_name
            ) or tech_profile.provider.full_name

        refresh = RefreshToken.for_user(user)

        return success_response(data={
            "token": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "phone_number": user.phone_number,
                "full_name": user.full_name,
                "role": user.role,
            },
            "technician": {
                "id": tech_profile.id if tech_profile else None,
                "provider_name": provider_name,
                "specialties": tech_profile.specialties if tech_profile else [],
                "is_active": tech_profile.is_active if tech_profile else False,
            },
        })


class OnboardingBusinessView(APIView):
    """GET/PUT /onboarding/business — Step 2: Business Identity."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = request.user.provider_profile
        return success_response(data={
            "business_name": profile.business_name or "",
            "tin_number": profile.tin_number or "",
            "service_categories": list(
                profile.service_categories.values_list("name", flat=True)
            ),
            "onboarding_step": profile.onboarding_step,
        })

    def put(self, request):
        profile = request.user.provider_profile
        profile.business_name = request.data.get("business_name", profile.business_name)
        profile.tin_number = request.data.get("tin_number", profile.tin_number)

        # Service categories
        category_slugs = request.data.get("service_categories", [])
        if category_slugs:
            categories = ServiceCategory.objects.filter(name__in=category_slugs, is_active=True)
            profile.service_categories.set(categories)

        if profile.onboarding_step < 2:
            profile.onboarding_step = 2
        profile.save(update_fields=["business_name", "tin_number", "onboarding_step", "updated_at"])

        return success_response(message="Business details saved.", data={"onboarding_step": 2})


class OnboardingLocationView(APIView):
    """GET/PUT /onboarding/location — Step 3: Geographic Mapping."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = request.user.provider_profile
        loc = profile.location
        return success_response(data={
            "lat": loc.y if loc else None,
            "lng": loc.x if loc else None,
            "search_area": profile.address or "",
            "specific_instructions": profile.address_instructions or "",
            "onboarding_step": profile.onboarding_step,
        })

    def put(self, request):
        profile = request.user.provider_profile
        lat = request.data.get("lat")
        lng = request.data.get("lng")

        if lat and lng:
            profile.location = Point(float(lng), float(lat), srid=4326)

        profile.address = request.data.get("search_area", profile.address)
        profile.address_instructions = request.data.get(
            "specific_instructions", profile.address_instructions,
        )

        if profile.onboarding_step < 3:
            profile.onboarding_step = 3
        profile.save(update_fields=[
            "location", "address", "address_instructions",
            "onboarding_step", "updated_at",
        ])

        return success_response(message="Location saved.", data={"onboarding_step": 3})


class OnboardingSubmitVerificationView(APIView):
    """POST /onboarding/submit-verification — Step 4: Submit docs for review."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        profile = request.user.provider_profile
        from apps.core.s3_utils import upload_file_to_s3

        # Intercept direct binary uploads if present
        if "business_license" in request.FILES:
            res = upload_file_to_s3(request.FILES["business_license"], "provider-docs")
            profile.business_license_url = res["file_url"] if res else profile.business_license_url
        else:
            profile.business_license_url = request.data.get("business_license_url", profile.business_license_url)
            
        if "tin_certificate" in request.FILES:
            res = upload_file_to_s3(request.FILES["tin_certificate"], "provider-docs")
            profile.tin_certificate_url = res["file_url"] if res else profile.tin_certificate_url
        else:
            profile.tin_certificate_url = request.data.get("tin_certificate_url", profile.tin_certificate_url)
            
        if "owner_id_front" in request.FILES:
            res = upload_file_to_s3(request.FILES["owner_id_front"], "provider-docs")
            profile.owner_id_url = res["file_url"] if res else profile.owner_id_url
        else:
            profile.owner_id_url = request.data.get("owner_id_front_url", profile.owner_id_url)

        profile.verification_status = ProviderProfile.VerificationStatus.PENDING
        profile.onboarding_step = 4
        profile.save(update_fields=[
            "business_license_url", "tin_certificate_url", "owner_id_url",
            "verification_status", "onboarding_step", "updated_at",
        ])

        return success_response(
            message="Documents submitted for verification. You will be notified once reviewed.",
            data={"onboarding_step": 4, "account_status": "PENDING_VERIFICATION"},
        )


# ══════════════════════════════════════════════════════════════════
# 3. DASHBOARD
# ══════════════════════════════════════════════════════════════════


class DashboardMetricsView(APIView):
    """GET /dashboard/metrics — Provider dashboard overview."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        user = request.user
        today = timezone.now().date()

        # Jobs today
        jobs_today = ServiceRequest.objects.filter(
            provider=user,
            status=ServiceRequest.Status.COMPLETED,
            completed_at__date=today,
        ).count()

        # Revenue today
        income_today = RevenueTransaction.objects.filter(
            provider=user, date__date=today,
        ).aggregate(total=Sum("amount"))["total"] or 0

        # Active technicians
        active_techs = Technician.objects.filter(
            provider=user, is_active=True,
        ).count()

        # Average response time (safe Python calculation instead of .extra())
        recent_accepted = ServiceRequest.objects.filter(
            provider=user,
            accepted_at__isnull=False,
            created_at__date__gte=today - timedelta(days=30),
        ).values_list("created_at", "accepted_at")

        if recent_accepted:
            total_mins = sum(
                (acc - cre).total_seconds() / 60
                for cre, acc in recent_accepted
            )
            avg_response = total_mins / len(recent_accepted)
        else:
            avg_response = 0

        # Revenue trend (last 7 days)
        trend = []
        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            day_total = RevenueTransaction.objects.filter(
                provider=user, date__date=day,
            ).aggregate(total=Sum("amount"))["total"] or 0
            trend.append({"date": str(day), "amount": float(day_total)})

        return success_response(data={
            "jobs_today": jobs_today,
            "logged_income_today": float(income_today),
            "active_technicians": active_techs,
            "avg_response_time_mins": round(float(avg_response), 1),
            "revenue_trend": trend,
        })


# ══════════════════════════════════════════════════════════════════
# 3. PROFILE SETTINGS
# ══════════════════════════════════════════════════════════════════


class ProfileSettingsView(APIView):
    """PATCH /profile/settings — Update business settings & gallery."""

    permission_classes = [IsAuthenticated]

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        profile = request.user.provider_profile
        return success_response(data={
            "public_phone": profile.public_phone,
            "address_instructions": profile.address_instructions,
            "facebook_url": profile.facebook_url,
            "telegram_channel": profile.telegram_channel,
            "gallery_urls": profile.gallery_urls or [],
        })

    def patch(self, request):
        profile = request.user.provider_profile

        fields_to_update = ["updated_at"]
        for field in [
            "public_phone", "address_instructions",
            "facebook_url", "telegram_channel",
        ]:
            if field in request.data:
                setattr(profile, field, request.data[field])
                fields_to_update.append(field)

        if "gallery_urls" in request.data:
            profile.gallery_urls = request.data["gallery_urls"]
            fields_to_update.append("gallery_urls")

        # Intercept multiple gallery image files
        gallery_images = request.FILES.getlist("gallery_images")
        if gallery_images:
            from apps.core.s3_utils import upload_file_to_s3
            current_urls = profile.gallery_urls or []
            for img in gallery_images:
                res = upload_file_to_s3(img, "provider-gallery")
                if res:
                    current_urls.append(res["file_url"])
            profile.gallery_urls = current_urls
            if "gallery_urls" not in fields_to_update:
                fields_to_update.append("gallery_urls")

        profile.save(update_fields=fields_to_update)

        return success_response(message="Profile settings updated.")


class ProfileAvailabilityView(APIView):
    """PATCH /profile/availability — Toggle online/offline status."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        profile = request.user.provider_profile
        return success_response(data={
            "is_online": profile.is_online,
        })

    def patch(self, request):
        profile = request.user.provider_profile
        is_online = request.data.get("is_online")

        if is_online is None:
            return error_response("is_online is required.", error_code="VALIDATION_ERROR")

        # Guard: check subscription before allowing online
        if is_online and not _is_subscription_active(profile):
            return error_response(
                "Your subscription has expired. Please renew to go online.",
                error_code="PAYMENT_REQUIRED",
                status=status.HTTP_402_PAYMENT_REQUIRED,
            )

        profile.is_online = is_online
        profile.save(update_fields=["is_online", "updated_at"])

        return success_response(
            message=f"You are now {'online' if is_online else 'offline'}.",
            data={"is_online": profile.is_online},
        )


# ══════════════════════════════════════════════════════════════════
# 3b. SERVICE CATEGORIES (PUBLIC)
# ══════════════════════════════════════════════════════════════════


class ServiceCategoryListView(APIView):
    """GET /service-categories — List all active service categories."""

    permission_classes = [AllowAny]

    def get(self, request):
        categories = ServiceCategory.objects.filter(is_active=True).order_by("name")
        data = [
            {
                "id": cat.id,
                "name": cat.name,
                "description": cat.description,
                "icon_url": cat.icon_url,
            }
            for cat in categories
        ]
        return success_response(data=data)


# ══════════════════════════════════════════════════════════════════
# 4. SERVICE CATALOG
# ══════════════════════════════════════════════════════════════════


class ProviderServiceSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default="")

    class Meta:
        model = ProviderService
        fields = [
            "id", "name", "base_price", "is_visible", "is_custom", 
            "category", "category_name", "created_at", "updated_at"
        ]
        read_only_fields = ["id", "is_custom", "category_name", "created_at", "updated_at"]


class ServiceListCreateView(APIView):
    """
    GET /services — List provider's services.
    POST /services — Add custom service.
    """

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        services = ProviderService.objects.filter(
            provider=request.user,
        ).select_related("category")

        data = ProviderServiceSerializer(services, many=True).data
        return success_response(data=data)

    def post(self, request):
        name = request.data.get("name", "").strip()
        if not name:
            return error_response("Service name is required.", error_code="VALIDATION_ERROR")

        if ProviderService.objects.filter(provider=request.user, name=name).exists():
            return error_response("A service with this name already exists.", error_code="VALIDATION_ERROR")

        category_id = request.data.get("category_id") or request.data.get("category")
        if category_id is not None:
            if isinstance(category_id, str) and not category_id.isdigit():
                from apps.services.models import ServiceCategory
                try:
                    cat = ServiceCategory.objects.get(name__iexact=category_id.strip())
                    category_id = cat.id
                except ServiceCategory.DoesNotExist:
                    return error_response(f"Category '{category_id}' not found.", error_code="VALIDATION_ERROR")
            elif isinstance(category_id, str) and category_id.isdigit():
                category_id = int(category_id)

        service = ProviderService.objects.create(
            provider=request.user,
            name=name,
            base_price=request.data.get("base_price"),
            is_visible=request.data.get("is_visible", True),
            is_custom=True,
            category_id=category_id,
        )
        return success_response(
            data=ProviderServiceSerializer(service).data,
            status=status.HTTP_201_CREATED,
        )


class ServiceUpdateView(APIView):
    """
    GET /services/{id} — View service details.
    PATCH /services/{id} — Update pricing & visibility.
    DELETE /services/{id} — Remove service.
    """

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request, pk):
        try:
            service = ProviderService.objects.get(pk=pk, provider=request.user)
        except ProviderService.DoesNotExist:
            return error_response("Service not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)
        return success_response(data=ProviderServiceSerializer(service).data)

    def put(self, request, pk):
        # Redirect PUT behavior strictly to the universal PATCH handler allowing flexible partials
        return self.patch(request, pk)

    def patch(self, request, pk):
        try:
            service = ProviderService.objects.get(pk=pk, provider=request.user)
        except ProviderService.DoesNotExist:
            return error_response("Service not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if "name" in request.data:
            service.name = request.data["name"]
        if "base_price" in request.data:
            service.base_price = request.data["base_price"]
        if "is_visible" in request.data:
            service.is_visible = request.data["is_visible"]
            
        category_id = request.data.get("category_id") or request.data.get("category")
        if category_id is not None:
            if isinstance(category_id, str) and not category_id.isdigit():
                from apps.services.models import ServiceCategory
                try:
                    cat = ServiceCategory.objects.get(name__iexact=category_id.strip())
                    category_id = cat.id
                except ServiceCategory.DoesNotExist:
                    return error_response(f"Category '{category_id}' not found.", error_code="VALIDATION_ERROR")
            elif isinstance(category_id, str) and category_id.isdigit():
                category_id = int(category_id)
            service.category_id = category_id

        from django.db import IntegrityError
        try:
            service.save()
        except IntegrityError:
            return error_response("A service with this name already exists.", error_code="VALIDATION_ERROR")

        return success_response(data=ProviderServiceSerializer(service).data)

    def delete(self, request, pk):
        """DELETE /services/{id} — Remove service from catalog."""
        try:
            service = ProviderService.objects.get(pk=pk, provider=request.user)
        except ProviderService.DoesNotExist:
            return error_response("Service not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        # Do not allow deleting system-standard services (only custom ones)
        if not service.is_custom:
            return error_response(
                "Cannot delete system-standard services. Try hiding it instead.",
                error_code="FORBIDDEN",
                status=status.HTTP_403_FORBIDDEN
            )

        service.delete()
        return success_response(message="Service deleted successfully.")


# ══════════════════════════════════════════════════════════════════
# 5. TECHNICIAN MANAGEMENT
# ══════════════════════════════════════════════════════════════════


class TechnicianSerializer(serializers.ModelSerializer):
    photo = serializers.ImageField(required=False, write_only=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True, default=None)

    class Meta:
        model = Technician
        fields = [
            "id", "user_id", "full_name", "phone_number",
            "assigned_vehicle_plate", "specialties",
            "photo_url", "photo", "rating", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "user_id", "rating", "created_at", "updated_at"]


class TechnicianListCreateView(generics.ListCreateAPIView):
    """
    GET /technicians — List technicians.
    POST /technicians — Add new technician + auto-create User account with 6-digit PIN.
    """

    serializer_class = TechnicianSerializer
    permission_classes = [IsAuthenticated, IsVerifiedProvider]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = None

    def get_queryset(self):
        return Technician.objects.filter(provider=self.request.user).select_related("user")

    def create(self, request, *args, **kwargs):
        """Override create to auto-generate a User account + PIN for the technician."""
        import secrets

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number", "").strip()
        full_name = serializer.validated_data.get("full_name", "").strip()

        if not phone_number:
            return error_response(
                "phone_number is required to create a technician account.",
                error_code="VALIDATION_ERROR",
            )

        # Check if a User with this phone already exists
        if User.objects.filter(phone_number=phone_number).exists():
            return error_response(
                f"A user with phone number {phone_number} already exists.",
                error_code="PHONE_EXISTS",
                status=status.HTTP_409_CONFLICT,
            )

        # Generate a cryptographically secure 6-digit PIN
        pin = str(secrets.randbelow(900000) + 100000)

        with transaction.atomic():
            # 1. Create the User account
            tech_user = User.objects.create_user(
                phone_number=phone_number,
                full_name=full_name,
                role=User.Role.TECHNICIAN,
                password=pin,
                is_verified=True,
            )

            # 2. Handle photo upload
            photo_url = serializer.validated_data.get("photo_url", "")
            if "photo" in request.FILES:
                from apps.core.s3_utils import upload_file_to_s3
                res = upload_file_to_s3(request.FILES["photo"], "provider-technicians")
                if res and "file_url" in res:
                    photo_url = res["file_url"]

            # 3. Create the Technician record linked to both provider and user
            technician = serializer.save(
                provider=request.user,
                user=tech_user,
                photo_url=photo_url,
            )

        # Build response with PIN shown ONCE
        data = TechnicianSerializer(technician).data
        data["initial_pin"] = pin

        return success_response(
            data=data,
            message="Technician created. Share the PIN with your mechanic — it won't be shown again.",
            status=status.HTTP_201_CREATED,
        )


class TechnicianDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    PUT /technicians/{id} — Update technician.
    DELETE /technicians/{id} — Soft delete (preserves job history).
    """

    serializer_class = TechnicianSerializer
    permission_classes = [IsAuthenticated, IsVerifiedProvider]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return Technician.objects.filter(provider=self.request.user)

    def update(self, request, *args, **kwargs):
        # Force partial updates for PUT as well, easing frontend integrations
        kwargs['partial'] = True
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        photo_url = serializer.instance.photo_url
        if "photo_url" in serializer.validated_data:
            photo_url = serializer.validated_data["photo_url"]

        if "photo" in self.request.FILES:
            from apps.core.s3_utils import upload_file_to_s3
            res = upload_file_to_s3(self.request.FILES["photo"], "provider-technicians")
            if res and "file_url" in res:
                photo_url = res["file_url"]

        serializer.save(photo_url=photo_url)

    def perform_destroy(self, instance):
        # Soft delete — keep record for job history
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# ══════════════════════════════════════════════════════════════════
# 6. INVENTORY
# ══════════════════════════════════════════════════════════════════


class SparePartSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = SparePart
        fields = [
            "id", "name", "category", "category_name", "price",
            "quantity", "low_stock_threshold", "description",
            "is_available", "is_low_stock", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_available", "is_low_stock", "created_at", "updated_at"]

    def get_is_low_stock(self, obj):
        return obj.quantity <= obj.low_stock_threshold


class InventoryListCreateView(generics.ListCreateAPIView):
    """
    GET /inventory — List spare parts.
    POST /inventory — Add spare part.
    """

    serializer_class = SparePartSerializer
    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get_queryset(self):
        qs = SparePart.objects.filter(
            provider=self.request.user,
        ).select_related("category")

        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__name__icontains=category)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search)

        return qs

    def perform_create(self, serializer):
        serializer.save(provider=self.request.user)


class InventoryUpdateView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /inventory/{id} — Manage spare part."""

    serializer_class = SparePartSerializer
    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get_queryset(self):
        return SparePart.objects.filter(provider=self.request.user)

    def update(self, request, *args, **kwargs):
        # Force partial updates for PUT as well
        kwargs['partial'] = True
        return super().update(request, *args, **kwargs)


class InventoryDeductView(APIView):
    """PATCH /inventory/{id}/deduct — Deduct stock."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def patch(self, request, pk):
        try:
            part = SparePart.objects.get(pk=pk, provider=request.user)
        except SparePart.DoesNotExist:
            return error_response("Part not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        qty = int(request.data.get("quantity", 0))
        if qty <= 0:
            return error_response("Quantity must be positive.", error_code="VALIDATION_ERROR")

        if part.quantity < qty:
            return error_response(
                f"Insufficient stock. Available: {part.quantity}.",
                error_code="INSUFFICIENT_STOCK",
            )

        part.quantity -= qty
        part.save(update_fields=["quantity", "updated_at"])

        data = {
            "quantity_remaining": part.quantity,
            "is_low_stock": part.quantity <= part.low_stock_threshold,
        }

        if part.quantity == 0:
            data["warning"] = "Part is now out of stock and hidden from driver app."

        return success_response(
            message=f"Deducted {qty} units.",
            data=data,
        )


# ══════════════════════════════════════════════════════════════════
# 7. JOBS (REQUEST QUEUE)
# ══════════════════════════════════════════════════════════════════


class JobListView(APIView):
    """GET /jobs — View incoming / active requests."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        status_filter = request.query_params.get("status", "")
        qs = ServiceRequest.objects.filter(
            provider=request.user,
        ).select_related("driver", "category", "technician")

        if status_filter == "scheduled":
            qs = qs.filter(
                is_scheduled=True,
                status__in=ServiceRequest.ACTIVE_STATUSES,
                scheduled_time__isnull=False,
            ).order_by("scheduled_time")
        elif status_filter:
            statuses = [s.strip().upper() for s in status_filter.split(",")]
            qs = qs.filter(status__in=statuses)

        jobs = []
        for sr in qs[:50]:
            jobs.append({
                "id": sr.id,
                "status": sr.status,
                "driver_name": sr.driver.full_name,
                "driver_phone": sr.driver.phone_number,
                "service_type": sr.category.name if sr.category else None,
                "description": sr.description,
                "address": sr.incident_address,
                "is_scheduled": sr.is_scheduled,
                "scheduled_time": sr.scheduled_time,
                "technician": sr.technician.full_name if sr.technician else None,
                "created_at": sr.created_at,
                "accepted_at": sr.accepted_at,
            })

        return success_response(data=jobs)


class JobAcceptView(APIView):
    """POST /jobs/{id}/accept — Accept request with technician + ETA."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        from services.job_service import JobService

        technician_id = request.data.get("technician_id")
        eta_minutes = request.data.get("eta_minutes")

        result = JobService.accept_job(
            job_id=pk,
            provider=request.user,
            technician_id=technician_id,
            eta_minutes=eta_minutes,
        )

        if not result.success:
            code_map = {"NOT_FOUND": status.HTTP_404_NOT_FOUND}
            return error_response(
                result.error,
                error_code=result.error_code,
                status=code_map.get(result.error_code, status.HTTP_409_CONFLICT),
            )

        return success_response(
            message="Job accepted.",
            data={
                "status": result.job.status,
                "request_stage": result.job.request_stage,
                "technician_id": technician_id,
                "eta_minutes": eta_minutes,
            },
        )


class JobRejectView(APIView):
    """POST /jobs/{id}/reject — Reject request."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        from services.job_service import JobService

        reason = request.data.get("reason", "")

        result = JobService.reject_job(
            job_id=pk,
            provider=request.user,
            reason=reason,
        )

        if not result.success:
            code_map = {
                "NOT_FOUND": status.HTTP_404_NOT_FOUND,
                "BAD_REQUEST": status.HTTP_400_BAD_REQUEST,
            }
            return error_response(
                result.error,
                error_code=result.error_code,
                status=code_map.get(result.error_code, status.HTTP_400_BAD_REQUEST),
            )

        return success_response(message="Job rejected.")


class JobStatusUpdateView(APIView):
    """PATCH /jobs/{id}/status — Update job status (EN_ROUTE → ARRIVED → IN_PROGRESS)."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def patch(self, request, pk):
        new_status = request.data.get("status", "").upper()

        ALLOWED = {"EN_ROUTE", "ARRIVED", "IN_PROGRESS", "DIAGNOSING", "QUOTE_PENDING", "QUOTE_ACCEPTED"}
        if new_status not in ALLOWED:
            return error_response(
                f"Status must be one of: {', '.join(ALLOWED)}.",
                error_code="VALIDATION_ERROR",
            )

        try:
            sr = ServiceRequest.objects.get(pk=pk, provider=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        try:
            sr.transition_to(new_status)
        except Exception as e:
            return error_response(str(e), error_code="BAD_REQUEST")

        # Notify driver on status change
        status_labels = {
            "EN_ROUTE": "on the way",
            "ARRIVED": "at your location",
            "IN_PROGRESS": "working on your vehicle",
        }
        Notification.objects.create(
            user=sr.driver,
            title="Service Update",
            message=f"Your technician is {status_labels.get(new_status, new_status)}.",
            notification_type=Notification.Type.REQUEST,
            related_object_id=sr.id,
            related_object_type="service_request",
        )

        # Send push notification
        send_push_notification(
            user=sr.driver,
            title="Service Update",
            body=f"Your technician is {status_labels.get(new_status, new_status)}.",
            data_payload={
                "type": "JOB_STATUS_UPDATE",
                "request_id": str(sr.id),
                "status": new_status,
            }
        )

        return success_response(
            message=f"Status updated to {new_status}.",
            data={"status": sr.status},
        )


class JobFinalizeView(APIView):
    """POST /jobs/{id}/finalize — Complete job and record revenue."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(pk=pk, provider=request.user)
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        allowed_final_statuses = [ServiceRequest.Status.IN_PROGRESS, ServiceRequest.Status.ON_THE_WAY]
        if getattr(sr, "is_scheduled", False):
            allowed_final_statuses.append(ServiceRequest.Status.ACCEPTED)

        if sr.status not in allowed_final_statuses:
            return error_response(
                "Can only finalize jobs that are in progress (or accepted appointments).",
                error_code="BAD_REQUEST",
            )

        total = request.data.get("total_amount_collected")
        if total is None:
            return error_response(
                "total_amount_collected is required.",
                error_code="VALIDATION_ERROR",
            )

        payment_method = request.data.get("payment_method", "CASH")
        internal_notes = request.data.get("internal_notes", "")

        # Finalize the request
        sr.total_collected = total
        sr.payment_method_used = payment_method
        sr.internal_notes = internal_notes
        sr.finalized_at = timezone.now()
        sr.transition_to(ServiceRequest.Status.COMPLETED)

        # Save finalization fields (transition_to already saves status)
        sr.save(update_fields=[
            "total_collected", "payment_method_used",
            "internal_notes", "finalized_at",
        ])

        # Create revenue entry
        RevenueTransaction.objects.create(
            provider=request.user,
            job=sr,
            technician=sr.technician,
            amount=total,
            payment_method=payment_method,
            type=RevenueTransaction.Type.APP,
            service_provided=sr.category.name if sr.category else "Service",
            date=timezone.now(),
            internal_notes=internal_notes,
        )

        # Notify driver to leave a review
        create_and_push(
            user=sr.driver,
            title="Service Completed",
            body="Your service has been completed. Please leave a review!",
            notif_type=Notification.Type.JOB_UPDATE,
            related_id=sr.id,
            related_type="service_request",
        )

        return success_response(
            message="Job finalized and revenue recorded.",
            data={"status": sr.status, "total_collected": float(total)},
        )


# ══════════════════════════════════════════════════════════════════
# 8. REVENUE JOURNAL
# ══════════════════════════════════════════════════════════════════


class RevenueTransactionListView(APIView):
    """GET /revenue/transactions — Paginated revenue history."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        qs = RevenueTransaction.objects.filter(
            provider=request.user,
        ).select_related("technician", "job")

        # Date filters
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        if date_from:
            qs = qs.filter(date__date__gte=date_from)
        if date_to:
            qs = qs.filter(date__date__lte=date_to)

        # Type filter
        tx_type = request.query_params.get("type")
        if tx_type and tx_type != "all":
            qs = qs.filter(type=tx_type.upper())

        data = []
        for tx in qs[:100]:
            data.append({
                "id": tx.id,
                "amount": float(tx.amount),
                "payment_method": tx.payment_method,
                "type": tx.type,
                "service_provided": tx.service_provided,
                "technician": tx.technician.full_name if tx.technician else None,
                "job_id": tx.job_id,
                "date": tx.date,
            })

        return success_response(data=data)


class RevenueWalkInView(APIView):
    """POST /revenue/walk-in — Log manual walk-in income."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request):
        amount = request.data.get("amount")
        if not amount:
            return error_response("Amount is required.", error_code="VALIDATION_ERROR")

        technician_id = request.data.get("technician_id")
        technician = None
        if technician_id:
            try:
                technician = Technician.objects.get(
                    pk=technician_id, provider=request.user,
                )
            except Technician.DoesNotExist:
                pass

        tx = RevenueTransaction.objects.create(
            provider=request.user,
            amount=amount,
            payment_method=request.data.get("payment_method", "CASH"),
            type=RevenueTransaction.Type.WALK_IN,
            service_provided=request.data.get("service_provided", "Walk-in service"),
            technician=technician,
            date=request.data.get("date", timezone.now()),
            internal_notes=request.data.get("internal_notes", ""),
        )

        return success_response(
            message="Walk-in revenue logged.",
            data={"id": tx.id, "amount": float(tx.amount)},
            status=status.HTTP_201_CREATED,
        )


class RevenueExportView(APIView):
    """GET /revenue/export — Export revenue as CSV download URL."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        qs = RevenueTransaction.objects.filter(
            provider=request.user,
        ).select_related("technician").order_by("-date")

        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        if date_from:
            qs = qs.filter(date__date__gte=date_from)
        if date_to:
            qs = qs.filter(date__date__lte=date_to)

        # Generate CSV in memory
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Date", "Type", "Service", "Amount (ETB)", "Payment Method", "Technician"])

        for tx in qs:
            writer.writerow([
                tx.date.strftime("%Y-%m-%d %H:%M") if tx.date else "",
                tx.type,
                tx.service_provided,
                float(tx.amount),
                tx.payment_method,
                tx.technician.full_name if tx.technician else "",
            ])

        csv_content = output.getvalue()
        output.close()

        # In production: save to S3 and return a presigned download URL.
        # For now return the CSV content directly.
        from django.http import HttpResponse
        response = HttpResponse(csv_content, content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="revenue_export_{timezone.now().date()}.csv"'
        return response


# ══════════════════════════════════════════════════════════════════
# 9. MESSAGING
# ══════════════════════════════════════════════════════════════════


class JobMessageListCreateView(APIView):
    """
    GET /jobs/{id}/messages — Get chat history.
    POST /jobs/{id}/messages — Send a message.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(
                pk=pk, provider=request.user,
            )
        except ServiceRequest.DoesNotExist:
            try:
                sr = ServiceRequest.objects.get(pk=pk, driver=request.user)
            except ServiceRequest.DoesNotExist:
                return error_response("Job not found.", error_code="NOT_FOUND",
                                      status=status.HTTP_404_NOT_FOUND)

        messages = ChatMessage.objects.filter(job=sr).select_related("sender")
        data = [
            {
                "id": msg.id,
                "sender_id": msg.sender_id,
                "sender_name": msg.sender.full_name,
                "content": msg.content,
                "created_at": msg.created_at,
            }
            for msg in messages
        ]

        return success_response(data=data)

    def post(self, request, pk):
        try:
            sr = ServiceRequest.objects.get(
                Q(provider=request.user) | Q(driver=request.user),
                pk=pk,
            )
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        # Only allow messaging during active states
        active_chat_states = [
            ServiceRequest.Status.ACCEPTED,
            ServiceRequest.Status.EN_ROUTE,
            ServiceRequest.Status.ARRIVED,
            ServiceRequest.Status.IN_PROGRESS,
            ServiceRequest.Status.ON_THE_WAY,
        ]
        if sr.status not in active_chat_states:
            return error_response(
                "Chat is only available during active jobs.",
                error_code="FORBIDDEN",
                status=status.HTTP_403_FORBIDDEN,
            )

        content = request.data.get("content", "").strip()
        if not content:
            return error_response("Message content is required.", error_code="VALIDATION_ERROR")

        msg = ChatMessage.objects.create(
            job=sr,
            sender=request.user,
            content=content,
        )

        return success_response(
            data={
                "id": msg.id,
                "sender_id": msg.sender_id,
                "content": msg.content,
                "created_at": msg.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


# ══════════════════════════════════════════════════════════════════
# 10. SUBSCRIPTIONS
# ══════════════════════════════════════════════════════════════════


class SubscriptionStatusView(APIView):
    """GET /subscriptions/status — Get current subscription status."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = request.user.provider_profile

        days_remaining = 0
        expires_on = profile.subscription_end_date
        if expires_on and expires_on > timezone.now():
            days_remaining = (expires_on - timezone.now()).days

        return success_response(data={
            "status": profile.subscription_status,
            "days_remaining": days_remaining,
            "expires_on": expires_on,
        })


class SubscriptionSubmitProofView(APIView):
    """POST /subscriptions/submit-proof — Submit manual payment proof."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        tx_ref = request.data.get("transaction_reference", "")
        receipt_url = request.data.get("receipt_url", "")
        payment_method = request.data.get("payment_method", "")
        
        # Intercept receipt binary file
        if "receipt_image" in request.FILES:
            from apps.core.s3_utils import upload_file_to_s3
            res = upload_file_to_s3(request.FILES["receipt_image"], "receipts")
            if res:
                receipt_url = res["file_url"]

        if not tx_ref:
            return error_response(
                "Transaction reference is required.",
                error_code="VALIDATION_ERROR",
            )

        # Get active subscription plan
        plan = SubscriptionPlan.objects.filter(is_active=True).first()
        if not plan:
            return error_response(
                "No active subscription plan found.",
                error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        PaymentRecord.objects.create(
            provider=request.user,
            plan=plan,
            amount=plan.price,
            status=PaymentRecord.Status.PENDING,
            payment_type=PaymentRecord.PaymentType.MANUAL_PROOF,
            transaction_reference=tx_ref,
            receipt_url=receipt_url,
            chapa_tx_ref=f"MANUAL-{uuid.uuid4().hex[:12]}",
        )

        # Update provider status
        profile = request.user.provider_profile
        profile.subscription_status = ProviderProfile.SubscriptionStatus.PENDING_RENEWAL
        profile.save(update_fields=["subscription_status"])

        return success_response(
            message="Payment proof submitted. You will be notified once verified.",
        )


class SubscriptionPayView(APIView):
    """POST /subscriptions/pay — Initiate Chapa/Telebirr gateway payment."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        plan = SubscriptionPlan.objects.filter(is_active=True).first()
        if not plan:
            return error_response(
                "No active subscription plan found.",
                error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        from apps.core.chapa_utils import generate_tx_ref, initialize_payment

        tx_ref = generate_tx_ref("RH-SUB")
        callback_url = f"{settings.BASE_URL}/api/v1/webhooks/chapa"
        return_url = request.data.get("return_url", settings.BASE_URL)

        name_parts = request.user.full_name.split() if request.user.full_name else [""]
        first_name = name_parts[0]
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

        record = PaymentRecord.objects.create(
            provider=request.user,
            plan=plan,
            amount=plan.price,
            status=PaymentRecord.Status.PENDING,
            payment_type=PaymentRecord.PaymentType.GATEWAY,
            chapa_tx_ref=tx_ref,
        )

        result = initialize_payment(
            amount=plan.price,
            tx_ref=tx_ref,
            callback_url=callback_url,
            return_url=return_url,
            first_name=first_name,
            last_name=last_name,
            phone_number=request.user.phone_number,
            title="RoadHero Subscription",
            description=f"{plan.name} — {plan.duration_days} days",
        )

        if not result:
            record.status = PaymentRecord.Status.FAILED
            record.save(update_fields=["status"])
            return error_response(
                "Payment initialization failed. Please try again.",
                error_code="PAYMENT_ERROR",
                status=status.HTTP_502_BAD_GATEWAY,
            )

        record.chapa_checkout_url = result["checkout_url"]
        record.save(update_fields=["chapa_checkout_url"])

        return success_response(data={
            "checkout_url": result["checkout_url"],
            "tx_ref": tx_ref,
        })


# ══════════════════════════════════════════════════════════════════
# 11. REVIEWS (PROVIDER SIDE)
# ══════════════════════════════════════════════════════════════════


class ReviewListView(APIView):
    """GET /reviews — Reviews overview with stats."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        reviews = Review.objects.filter(
            provider=request.user,
        ).select_related("driver", "service_request")

        profile = request.user.provider_profile

        # Response rate
        total_incoming = ServiceRequest.objects.filter(provider=request.user).count()
        total_accepted = ServiceRequest.objects.filter(
            provider=request.user,
            status__in=[
                ServiceRequest.Status.COMPLETED,
                ServiceRequest.Status.ACCEPTED,
                ServiceRequest.Status.EN_ROUTE,
                ServiceRequest.Status.ARRIVED,
                ServiceRequest.Status.IN_PROGRESS,
            ],
        ).count()
        response_rate = round((total_accepted / total_incoming * 100) if total_incoming else 0, 1)

        review_data = []
        for r in reviews[:50]:
            review_data.append({
                "id": r.id,
                "driver_name": r.driver.full_name,
                "rating": r.rating,
                "comment": r.comment,
                "tags": r.tags,
                "date": r.created_at.date(),
                "is_resolved": r.is_resolved,
                "reply_message": r.reply_message,
            })

        return success_response(data={
            "overall_rating": float(profile.rating_avg),
            "response_rate_percentage": response_rate,
            "total_reviews": reviews.count(),
            "reviews": review_data,
        })


class ReviewReplyView(APIView):
    """POST /reviews/{id}/reply — Reply to a review."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def post(self, request, pk):
        try:
            review = Review.objects.get(pk=pk, provider=request.user)
        except Review.DoesNotExist:
            return error_response("Review not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        review.reply_message = request.data.get("reply_message", "")
        review.reply_at = timezone.now()
        review.is_resolved = request.data.get("mark_resolved", False)
        review.save(update_fields=["reply_message", "reply_at", "is_resolved", "updated_at"])

        # Notify driver about the reply
        create_and_push(
            user=review.driver,
            title="Provider Replied to Your Review",
            body=f"{request.user.full_name} replied to your review.",
            notif_type=Notification.Type.REVIEW,
            related_id=review.id,
            related_type="review",
        )

        return success_response(message="Reply posted.")


class ReviewResolveView(APIView):
    """PATCH /reviews/{id}/resolve — Mark a review as resolved."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def patch(self, request, pk):
        try:
            review = Review.objects.get(pk=pk, provider=request.user)
        except Review.DoesNotExist:
            return error_response("Review not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        review.is_resolved = True
        review.save(update_fields=["is_resolved", "updated_at"])

        create_and_push(
            user=review.driver,
            title="Review Issue Resolved",
            body=f"{request.user.full_name} has marked your review issue as resolved.",
            notif_type=Notification.Type.REVIEW,
            related_id=review.id,
            related_type="review",
        )

        return success_response(message="Review marked as resolved.")


# ══════════════════════════════════════════════════════════════════
# 12. NOTIFICATIONS & UTILITIES
# ══════════════════════════════════════════════════════════════════


class ProviderNotificationListView(generics.ListAPIView):
    """GET /notifications — Provider notifications."""

    permission_classes = [IsAuthenticated]

    class NotifSerializer(serializers.ModelSerializer):
        class Meta:
            model = Notification
            fields = [
                "id", "title", "message", "notification_type",
                "is_read", "related_object_id", "related_object_type",
                "created_at",
            ]
            read_only_fields = fields

    serializer_class = NotifSerializer

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by("-created_at")


class ProviderMarkNotificationReadView(APIView):
    """PATCH /notifications/{id}/read — Mark single notification as read."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            notif = Notification.objects.get(pk=pk, user=request.user)
        except Notification.DoesNotExist:
            return error_response("Notification not found.",
                                  error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return success_response(message="Notification marked as read.")


class ProviderMarkAllNotificationsReadView(APIView):
    """PATCH /notifications/read-all — Mark all notifications as read."""

    permission_classes = [IsAuthenticated]

    def patch(self, request):
        count = Notification.objects.filter(
            user=request.user, is_read=False,
        ).update(is_read=True)
        return success_response(
            message=f"{count} notifications marked as read.",
        )


class ProviderUploadURLView(APIView):
    """POST /utils/upload-url — Get presigned S3 upload URL."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        file_name = request.data.get("file_name", "")
        content_type = request.data.get("content_type", "application/octet-stream")

        if not file_name:
            return error_response("file_name is required.", error_code="VALIDATION_ERROR")

        from apps.core.s3_utils import generate_presigned_put_url
        presigned = generate_presigned_put_url(file_name, content_type)

        if not presigned:
            return error_response(
                "Could not generate upload URL.",
                error_code="S3_ERROR",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return success_response(data=presigned)


class ProviderDirectUploadView(APIView):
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

        result = upload_file_to_s3(file_obj, folder="provider-uploads")
        if not result:
            return error_response(
                "Upload failed. Please try again.",
                error_code="S3_ERROR",
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return success_response(data=result)


# ══════════════════════════════════════════════════════════════════
# 13. NOTIFICATION PREFERENCES
# ══════════════════════════════════════════════════════════════════


class NotificationPreferencesView(APIView):
    """GET/PATCH /profile/notification-preferences — Notification settings."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = request.user.provider_profile
        return success_response(data={
            "push_notifications": request.user.push_notifications,
            "email_notifications": profile.email_notifications,
        })

    def patch(self, request):
        user = request.user
        profile = user.provider_profile
        user_fields = []
        profile_fields = ["updated_at"]

        if "push_notifications" in request.data:
            user.push_notifications = request.data["push_notifications"]
            user_fields.append("push_notifications")

        if "email_notifications" in request.data:
            profile.email_notifications = request.data["email_notifications"]
            profile_fields.append("email_notifications")

        if user_fields:
            user.save(update_fields=user_fields)
        if len(profile_fields) > 1:
            profile.save(update_fields=profile_fields)

        return success_response(message="Notification preferences updated.", data={
            "push_notifications": user.push_notifications,
            "email_notifications": profile.email_notifications,
        })


# ══════════════════════════════════════════════════════════════════
# 14. PASSWORD CHANGE
# ══════════════════════════════════════════════════════════════════


class ProviderChangePasswordView(APIView):
    """POST /profile/change-password — Change provider password."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        current = request.data.get("current_password", "")
        new_pw = request.data.get("new_password", "")
        confirm = request.data.get("confirm_password", "")

        if not all([current, new_pw, confirm]):
            return error_response(
                "current_password, new_password, and confirm_password are required.",
                error_code="VALIDATION_ERROR",
            )

        if new_pw != confirm:
            return error_response(
                "new_password and confirm_password do not match.",
                error_code="VALIDATION_ERROR",
            )

        if len(new_pw) < 8:
            return error_response(
                "Password must be at least 8 characters.",
                error_code="VALIDATION_ERROR",
            )

        if not request.user.check_password(current):
            return error_response(
                "Current password is incorrect.",
                error_code="UNAUTHORIZED",
                status=status.HTTP_401_UNAUTHORIZED,
            )

        request.user.set_password(new_pw)
        request.user.save(update_fields=["password"])

        return success_response(message="Password changed successfully.")


# ══════════════════════════════════════════════════════════════════
# 15. SUPPORT & DISPUTE THREADS
# ══════════════════════════════════════════════════════════════════


class SupportThreadListCreateView(APIView):
    """
    GET /support/threads — List support/dispute threads.
    POST /support/threads — Create a new thread.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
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
            unread = t.messages.exclude(sender=request.user).count()  # Simple unread approx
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
                "unread_count": unread,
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
            return error_response(
                "participant_id is required.",
                error_code="VALIDATION_ERROR",
            )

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

        # Create initial message if provided
        if initial_message:
            SupportMessage.objects.create(
                thread=thread,
                sender=request.user,
                content=initial_message,
            )

        # Notify the participant
        notif_type = (
            Notification.Type.DISPUTE
            if thread_type == "DISPUTE"
            else Notification.Type.CHAT
        )
        create_and_push(
            user=participant,
            title=f"New {'Dispute' if thread_type == 'DISPUTE' else 'Support'} Thread",
            body=subject or f"{request.user.full_name} opened a conversation with you.",
            notif_type=notif_type,
            related_id=thread.id,
            related_type="support_thread",
        )

        return success_response(
            message="Thread created.",
            data={"thread_id": thread.id},
            status=status.HTTP_201_CREATED,
        )


class SupportMessageListCreateView(APIView):
    """
    GET /support/threads/{id}/messages — Get messages.
    POST /support/threads/{id}/messages — Send a message.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, thread_id):
        try:
            thread = SupportThread.objects.get(
                pk=thread_id,
            )
        except SupportThread.DoesNotExist:
            return error_response("Thread not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        # Ensure user is a participant
        if request.user not in (thread.initiator, thread.participant):
            return error_response("Access denied.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        messages = thread.messages.select_related("sender").order_by("created_at")
        data = [
            {
                "id": m.id,
                "sender": {
                    "id": m.sender_id,
                    "name": m.sender.full_name,
                    "role": m.sender.role,
                },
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

        # Update thread timestamp
        thread.save(update_fields=["updated_at"])

        # Notify the other party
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


class SupportThreadResolveView(APIView):
    """PATCH /support/threads/{id}/resolve — Resolve/close a thread."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, thread_id):
        try:
            thread = SupportThread.objects.get(pk=thread_id)
        except SupportThread.DoesNotExist:
            return error_response("Thread not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if request.user not in (thread.initiator, thread.participant):
            return error_response("Access denied.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        new_status = request.data.get("status", "RESOLVED").upper()
        if new_status not in ("RESOLVED", "CLOSED"):
            return error_response("Status must be RESOLVED or CLOSED.", error_code="VALIDATION_ERROR")

        thread.status = new_status
        thread.save(update_fields=["status", "updated_at"])

        # Notify the other party
        recipient = (
            thread.participant if request.user == thread.initiator
            else thread.initiator
        )
        create_and_push(
            user=recipient,
            title=f"Thread {new_status.title()}",
            body=f"{request.user.full_name} has {new_status.lower()} the support thread.",
            notif_type=Notification.Type.DISPUTE if thread.thread_type == "DISPUTE" else Notification.Type.CHAT,
            related_id=thread.id,
            related_type="support_thread",
        )

        return success_response(message=f"Thread {new_status.lower()}.")


# ══════════════════════════════════════════════════════════════════
# V2 — PHASE 2: QUOTE ENGINE
# ══════════════════════════════════════════════════════════════════


class QuoteItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceQuoteItem
        fields = [
            "id", "item_type", "spare_part", "description",
            "quantity", "unit_price", "line_total", "created_at",
        ]
        read_only_fields = ["id", "line_total", "created_at"]


class QuoteSerializer(serializers.ModelSerializer):
    items = QuoteItemSerializer(many=True, read_only=True)

    class Meta:
        model = ServiceQuote
        fields = [
            "id", "job", "technician", "provider", "status",
            "notes", "rejection_reason", "total_amount",
            "approved_at", "rejected_at", "items",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "provider", "status", "total_amount",
            "approved_at", "rejected_at", "created_at", "updated_at",
        ]


def _get_provider(user):
    """Return the owning provider User for either a provider or their technician."""
    if getattr(user, "role", "") == "TECHNICIAN":
        return user.technician_profile.provider if hasattr(user, "technician_profile") else user
    return user


class QuoteCreateView(APIView):
    """POST /jobs/{job_id}/quotes — Create a new quote for a job."""

    permission_classes = [IsAuthenticated, IsProviderOrTechnician]

    def get(self, request, pk):
        provider_user = _get_provider(request.user)
        try:
            sr = ServiceRequest.objects.get(pk=pk, provider=provider_user)
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        quotes = sr.quotes.all().order_by("-created_at")
        return success_response(data=QuoteSerializer(quotes, many=True).data)

    def post(self, request, pk):
        provider_user = _get_provider(request.user)
        try:
            sr = ServiceRequest.objects.get(pk=pk, provider=provider_user)
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if sr.status not in (
            ServiceRequest.Status.ACCEPTED,
            ServiceRequest.Status.EN_ROUTE,
            ServiceRequest.Status.ARRIVED,
            ServiceRequest.Status.DIAGNOSING,
            ServiceRequest.Status.IN_PROGRESS,
            ServiceRequest.Status.QUOTE_ACCEPTED,
        ):
            return error_response(
                "Quotes can only be created for active jobs (accepted through in-progress).",
                error_code="BAD_REQUEST",
            )

        technician_id = request.data.get("technician_id")
        tech = None
        if technician_id:
            try:
                tech = Technician.objects.get(
                    pk=technician_id, provider=provider_user, is_active=True,
                )
            except Technician.DoesNotExist:
                return error_response("Technician not found.", error_code="NOT_FOUND")
        elif getattr(request.user, "role", "") == "TECHNICIAN" and hasattr(request.user, "technician_profile"):
            tech = request.user.technician_profile

        quote = ServiceQuote.objects.create(
            job=sr,
            technician=tech or sr.technician,
            provider=provider_user,
            notes=request.data.get("notes", ""),
        )

        return success_response(
            data=QuoteSerializer(quote).data,
            message="Quote draft created.",
            status=status.HTTP_201_CREATED,
        )


class QuoteItemAddView(APIView):
    """POST /quotes/{quote_id}/items — Add line item to a quote."""

    permission_classes = [IsAuthenticated, IsProviderOrTechnician]

    def post(self, request, quote_id):
        provider_user = _get_provider(request.user)
        try:
            quote = ServiceQuote.objects.get(
                pk=quote_id, provider=provider_user,
                status__in=[ServiceQuote.Status.DRAFT, ServiceQuote.Status.REVISED],
            )
        except ServiceQuote.DoesNotExist:
            return error_response(
                "Quote not found or not editable.",
                error_code="NOT_FOUND",
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = QuoteItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        item = serializer.save(quote=quote)
        quote.recalculate_total()

        return success_response(
            data=QuoteItemSerializer(item).data,
            message="Item added to quote.",
            status=status.HTTP_201_CREATED,
        )


class QuoteItemRemoveView(APIView):
    """DELETE /quotes/{quote_id}/items/{item_id} — Remove line item."""

    permission_classes = [IsAuthenticated, IsProviderOrTechnician]

    def delete(self, request, quote_id, item_id):
        provider_user = _get_provider(request.user)
        try:
            quote = ServiceQuote.objects.get(
                pk=quote_id, provider=provider_user,
                status__in=[ServiceQuote.Status.DRAFT, ServiceQuote.Status.REVISED],
            )
        except ServiceQuote.DoesNotExist:
            return error_response("Quote not found or not editable.",
                                  error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)
        try:
            item = quote.items.get(pk=item_id)
        except ServiceQuoteItem.DoesNotExist:
            return error_response("Item not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        item.delete()
        quote.recalculate_total()
        return success_response(message="Item removed.")


class QuoteSubmitView(APIView):
    """POST /quotes/{quote_id}/submit — Send quote to driver for approval."""

    permission_classes = [IsAuthenticated, IsProviderOrTechnician]

    def post(self, request, quote_id):
        provider_user = _get_provider(request.user)
        try:
            quote = ServiceQuote.objects.get(
                pk=quote_id, provider=provider_user,
                status__in=[ServiceQuote.Status.DRAFT, ServiceQuote.Status.REVISED],
            )
        except ServiceQuote.DoesNotExist:
            return error_response("Quote not found or already submitted.",
                                  error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        if not quote.items.exists():
            return error_response(
                "Cannot submit an empty quote. Add at least one item.",
                error_code="VALIDATION_ERROR",
            )

        quote.recalculate_total()
        quote.status = ServiceQuote.Status.SENT
        quote.save(update_fields=["status", "updated_at"])

        # Transition job to QUOTE_PENDING if appropriate
        sr = quote.job
        if sr.status in (
            ServiceRequest.Status.ARRIVED,
            ServiceRequest.Status.DIAGNOSING,
        ):
            try:
                sr.transition_to(ServiceRequest.Status.DIAGNOSING)
            except Exception:
                pass
            try:
                sr.transition_to(ServiceRequest.Status.QUOTE_PENDING)
            except Exception:
                pass

        # Notify driver
        create_and_push(
            user=sr.driver,
            title="Quote Received",
            body=f"You've received a service quote for {quote.total_amount} ETB. Please review and approve.",
            notif_type=Notification.Type.JOB_UPDATE,
            related_id=sr.id,
            related_type="service_request",
            data_payload={"quote_id": str(quote.id)},
        )

        return success_response(
            data=QuoteSerializer(quote).data,
            message="Quote sent to driver.",
        )


class QuoteDetailView(APIView):
    """GET /quotes/{quote_id} — View quote details (provider or driver)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, quote_id):
        try:
            quote = ServiceQuote.objects.select_related(
                "job", "technician", "provider",
            ).prefetch_related("items").get(pk=quote_id)
        except ServiceQuote.DoesNotExist:
            return error_response("Quote not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        # Allow access for the provider who created it OR the driver who owns the job
        if request.user != quote.provider and request.user != quote.job.driver:
            return error_response("Access denied.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        return success_response(data=QuoteSerializer(quote).data)


class QuoteApproveView(APIView):
    """
    POST /quotes/{quote_id}/approve — Driver approves a quote.
    Delegates to QuoteEngine for inventory reservation conversion and state transitions.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, quote_id):
        from services.quote_engine import QuoteEngine

        result = QuoteEngine.approve_quote(
            quote_id=quote_id,
            driver=request.user,
        )

        if not result.success:
            code_map = {
                "NOT_FOUND": status.HTTP_404_NOT_FOUND,
                "FORBIDDEN": status.HTTP_403_FORBIDDEN,
                "QUOTE_EXPIRED": status.HTTP_410_GONE,
                "INSUFFICIENT_STOCK": status.HTTP_409_CONFLICT,
            }
            return error_response(
                result.error,
                error_code=result.error_code,
                status=code_map.get(result.error_code, status.HTTP_400_BAD_REQUEST),
            )

        return success_response(
            data=QuoteSerializer(result.quote).data,
            message="Quote approved. Work can proceed.",
        )


class QuoteRejectView(APIView):
    """POST /quotes/{quote_id}/reject — Driver rejects a quote (with optional counter-offer)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, quote_id):
        from services.quote_engine import QuoteEngine

        reason = request.data.get("reason", "")
        counter_amount = request.data.get("counter_amount")

        result = QuoteEngine.reject_quote(
            quote_id=quote_id,
            driver=request.user,
            reason=reason,
            counter_amount=float(counter_amount) if counter_amount else None,
        )

        if not result.success:
            code_map = {
                "NOT_FOUND": status.HTTP_404_NOT_FOUND,
                "FORBIDDEN": status.HTTP_403_FORBIDDEN,
            }
            return error_response(
                result.error,
                error_code=result.error_code,
                status=code_map.get(result.error_code, status.HTTP_400_BAD_REQUEST),
            )

        return success_response(message="Quote rejected.")


# ══════════════════════════════════════════════════════════════════
# V2 — PHASE 3: TECHNICIAN ENDPOINTS
# ══════════════════════════════════════════════════════════════════


class TechJobListView(APIView):
    """GET /tech/jobs — List jobs assigned to the logged-in technician."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != User.Role.TECHNICIAN:
            return error_response("Technician access only.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        tech_profile = getattr(request.user, "technician_profile", None)
        if not tech_profile:
            return error_response("No technician profile.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        status_filter = request.query_params.get("status", "")
        qs = ServiceRequest.objects.filter(
            technician=tech_profile,
        ).select_related("driver", "category", "provider")

        if status_filter:
            statuses = [s.strip().upper() for s in status_filter.split(",")]
            qs = qs.filter(status__in=statuses)
        else:
            # Default: only active jobs (exclude terminal statuses)
            qs = qs.filter(status__in=ServiceRequest.ACTIVE_STATUSES)

        jobs = []
        for sr in qs[:50]:
            jobs.append({
                "id": sr.id,
                "status": sr.status,
                "driver_name": sr.driver.full_name,
                "driver_phone": sr.driver.phone_number,
                "service_type": sr.category.name if sr.category else None,
                "description": sr.description,
                "address": sr.incident_address,
                "provider_name": sr.provider.full_name if sr.provider else "",
                "created_at": sr.created_at,
                "accepted_at": sr.accepted_at,
            })

        return success_response(data=jobs)


class TechJobStatusUpdateView(APIView):
    """PATCH /tech/jobs/{id}/status — Technician updates job status."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if request.user.role != User.Role.TECHNICIAN:
            return error_response("Technician access only.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        tech_profile = getattr(request.user, "technician_profile", None)
        if not tech_profile:
            return error_response("No technician profile.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get("status", "").upper()
        ALLOWED = {
            "EN_ROUTE", "ARRIVED", "DIAGNOSING",
            "IN_PROGRESS", "COMPLETED",
        }
        if new_status not in ALLOWED:
            return error_response(
                f"Status must be one of: {', '.join(sorted(ALLOWED))}.",
                error_code="VALIDATION_ERROR",
            )

        try:
            sr = ServiceRequest.objects.get(pk=pk, technician=tech_profile)
        except ServiceRequest.DoesNotExist:
            return error_response("Job not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        try:
            sr.transition_to(new_status)
        except Exception as e:
            return error_response(str(e), error_code="BAD_REQUEST")

        # Notify driver
        status_labels = {
            "EN_ROUTE": "on the way",
            "ARRIVED": "at your location",
            "DIAGNOSING": "inspecting your vehicle",
            "IN_PROGRESS": "working on your vehicle",
            "COMPLETED": "finished the service",
        }
        create_and_push(
            user=sr.driver,
            title="Service Update",
            body=f"Your technician is {status_labels.get(new_status, new_status)}.",
            notif_type=Notification.Type.JOB_UPDATE,
            related_id=sr.id,
            related_type="service_request",
        )

        return success_response(
            message=f"Status updated to {new_status}.",
            data={"status": sr.status},
        )


class TechProfileView(APIView):
    """GET /tech/profile — Get logged-in technician's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != User.Role.TECHNICIAN:
            return error_response("Technician access only.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        tech = getattr(request.user, "technician_profile", None)
        if not tech:
            return error_response("No technician profile.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        provider_profile = getattr(tech.provider, "provider_profile", None)
        return success_response(data={
            "id": tech.id,
            "user_id": request.user.id,
            "full_name": tech.full_name,
            "phone_number": request.user.phone_number,
            "specialties": tech.specialties,
            "photo_url": tech.photo_url,
            "rating": str(tech.rating),
            "is_active": tech.is_active,
            "provider": {
                "id": tech.provider.id,
                "name": provider_profile.business_name if provider_profile else tech.provider.full_name,
            },
        })


# ══════════════════════════════════════════════════════════════════
# V2 — PHASE 4: ADVANCED ANALYTICS
# ══════════════════════════════════════════════════════════════════


class AnalyticsRevenueBreakdownView(APIView):
    """GET /analytics/revenue — Revenue breakdown by period and type."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        days = int(request.query_params.get("days", 30))
        since = timezone.now().date() - timedelta(days=days)

        txns = RevenueTransaction.objects.filter(
            provider=request.user,
            date__date__gte=since,
        )

        total = txns.aggregate(total=Sum("amount"))["total"] or 0
        by_type = list(txns.values("type").annotate(
            total=Sum("amount"), count=Count("id"),
        ))
        by_method = list(txns.values("payment_method").annotate(
            total=Sum("amount"), count=Count("id"),
        ))

        # Daily trend
        daily = []
        for i in range(days - 1, -1, -1):
            day = timezone.now().date() - timedelta(days=i)
            day_total = txns.filter(date__date=day).aggregate(
                total=Sum("amount"),
            )["total"] or 0
            daily.append({"date": str(day), "amount": float(day_total)})

        return success_response(data={
            "period_days": days,
            "total_revenue": float(total),
            "by_type": [{
                "type": r["type"],
                "total": float(r["total"]),
                "count": r["count"],
            } for r in by_type],
            "by_payment_method": [{
                "method": r["payment_method"],
                "total": float(r["total"]),
                "count": r["count"],
            } for r in by_method],
            "daily_trend": daily,
        })


class AnalyticsTopPartsView(APIView):
    """GET /analytics/top-parts — Top selling spare parts based on quote items."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        limit = int(request.query_params.get("limit", 10))
        days = int(request.query_params.get("days", 30))
        since = timezone.now() - timedelta(days=days)

        top_parts = (
            ServiceQuoteItem.objects.filter(
                quote__provider=request.user,
                quote__status=ServiceQuote.Status.APPROVED,
                item_type=ServiceQuoteItem.ItemType.PART,
                quote__approved_at__gte=since,
            )
            .values("description")
            .annotate(
                total_qty=Sum("quantity"),
                total_revenue=Sum("line_total"),
                usage_count=Count("id"),
            )
            .order_by("-total_qty")[:limit]
        )

        return success_response(data={
            "period_days": days,
            "top_parts": [{
                "name": p["description"],
                "total_quantity": p["total_qty"],
                "total_revenue": float(p["total_revenue"]),
                "usage_count": p["usage_count"],
            } for p in top_parts],
        })


class AnalyticsTechPerformanceView(APIView):
    """GET /analytics/technicians — Performance metrics per technician."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        days = int(request.query_params.get("days", 30))
        since = timezone.now() - timedelta(days=days)

        techs = Technician.objects.filter(
            provider=request.user,
            is_active=True,
        )

        results = []
        for tech in techs:
            jobs = ServiceRequest.objects.filter(
                technician=tech,
                created_at__gte=since,
            )
            completed = jobs.filter(status=ServiceRequest.Status.COMPLETED).count()
            total = jobs.count()
            revenue = RevenueTransaction.objects.filter(
                technician=tech,
                date__gte=since,
            ).aggregate(total=Sum("amount"))["total"] or 0

            results.append({
                "technician_id": tech.id,
                "name": tech.full_name,
                "jobs_total": total,
                "jobs_completed": completed,
                "completion_rate": round(completed / total * 100, 1) if total > 0 else 0,
                "revenue_generated": float(revenue),
                "rating": str(tech.rating),
            })

        results.sort(key=lambda r: r["jobs_completed"], reverse=True)

        return success_response(data={
            "period_days": days,
            "technicians": results,
        })


class TechJobHistoryView(APIView):
    """GET /tech/jobs/history — Technician's completed job history."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != User.Role.TECHNICIAN:
            return error_response("Technician access only.", error_code="FORBIDDEN",
                                  status=status.HTTP_403_FORBIDDEN)

        tech = getattr(request.user, "technician_profile", None)
        if not tech:
            return error_response("No technician profile.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)

        days = int(request.query_params.get("days", 30))
        since = timezone.now() - timedelta(days=days)

        jobs = ServiceRequest.objects.filter(
            technician=tech,
            status=ServiceRequest.Status.COMPLETED,
            completed_at__gte=since,
        ).select_related("driver", "category").order_by("-completed_at")[:50]

        data = [{
            "id": sr.id,
            "service_type": sr.category.name if sr.category else "General",
            "driver_name": sr.driver.full_name,
            "description": sr.description,
            "total_collected": str(sr.total_collected or 0),
            "completed_at": sr.completed_at,
        } for sr in jobs]

        return success_response(data={
            "period_days": days,
            "total_completed": len(data),
            "jobs": data,
        })


# ══════════════════════════════════════════════════════════════════
# V2 — AVAILABILITY / SCHEDULING
# ══════════════════════════════════════════════════════════════════


class AvailabilityListCreateView(APIView):
    """GET/POST /availability/ — List or create weekly availability slots."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        from apps.provider.models import ProviderAvailability

        slots = ProviderAvailability.objects.filter(provider=request.user)
        days_map = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        data = [
            {
                "id": s.pk,
                "day_of_week": s.day_of_week,
                "day_name": days_map[s.day_of_week] if s.day_of_week < 7 else "?",
                "open_time": str(s.open_time),
                "close_time": str(s.close_time),
                "is_available": s.is_available,
                "max_concurrent_jobs": s.max_concurrent_jobs,
            }
            for s in slots
        ]
        return success_response(data=data)

    def post(self, request):
        from apps.provider.models import ProviderAvailability

        day = request.data.get("day_of_week")
        open_time = request.data.get("open_time")
        close_time = request.data.get("close_time")
        max_jobs = request.data.get("max_concurrent_jobs", 3)

        if day is None or not open_time or not close_time:
            return error_response(
                "day_of_week, open_time, and close_time are required.",
                error_code="VALIDATION_ERROR",
                status=status.HTTP_400_BAD_REQUEST,
            )

        slot, created = ProviderAvailability.objects.update_or_create(
            provider=request.user,
            day_of_week=day,
            open_time=open_time,
            defaults={
                "close_time": close_time,
                "is_available": True,
                "max_concurrent_jobs": max_jobs,
            },
        )

        return success_response(
            data={"id": slot.pk, "created": created},
            message="Availability slot saved.",
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AvailabilityDeleteView(APIView):
    """DELETE /availability/{pk}/ — Remove an availability slot."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def delete(self, request, pk):
        from apps.provider.models import ProviderAvailability

        deleted, _ = ProviderAvailability.objects.filter(
            pk=pk, provider=request.user,
        ).delete()

        if not deleted:
            return error_response("Slot not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)
        return success_response(message="Availability slot removed.")


class UnavailabilityListCreateView(APIView):
    """GET/POST /availability/unavailable/ — List or create closure dates."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def get(self, request):
        from apps.provider.models import ProviderUnavailability

        items = ProviderUnavailability.objects.filter(provider=request.user)
        data = [
            {"id": u.pk, "date": str(u.date), "reason": u.reason}
            for u in items
        ]
        return success_response(data=data)

    def post(self, request):
        from apps.provider.models import ProviderUnavailability

        date_str = request.data.get("date")
        reason = request.data.get("reason", "")

        if not date_str:
            return error_response(
                "date is required (YYYY-MM-DD).",
                error_code="VALIDATION_ERROR",
                status=status.HTTP_400_BAD_REQUEST,
            )

        obj, created = ProviderUnavailability.objects.update_or_create(
            provider=request.user,
            date=date_str,
            defaults={"reason": reason},
        )

        return success_response(
            data={"id": obj.pk, "created": created},
            message="Unavailability saved.",
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class UnavailabilityDeleteView(APIView):
    """DELETE /availability/unavailable/{pk}/ — Remove a closure date."""

    permission_classes = [IsAuthenticated, IsVerifiedProvider]

    def delete(self, request, pk):
        from apps.provider.models import ProviderUnavailability

        deleted, _ = ProviderUnavailability.objects.filter(
            pk=pk, provider=request.user,
        ).delete()

        if not deleted:
            return error_response("Entry not found.", error_code="NOT_FOUND",
                                  status=status.HTTP_404_NOT_FOUND)
        return success_response(message="Unavailability removed.")
