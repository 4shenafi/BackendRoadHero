"""
Views for authentication and user profile management.
"""

import random
import logging
from datetime import timedelta

from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView as BaseTokenRefreshView
from django.conf import settings

from apps.core.permissions import IsDriver, IsProvider
from apps.core.response import success_response, error_response


# ────────────────────────────────────────────────────────────────
# OTP Rate Limiting Helpers
# ────────────────────────────────────────────────────────────────

def _get_redis_client():
    """Get Redis client for rate limiting."""
    import redis
    try:
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/1')
        return redis.from_url(redis_url, decode_responses=True)
    except Exception:
        return None


def _check_otp_rate_limit(phone_number: str, purpose: str) -> tuple[bool, int]:
    """
    Check OTP rate limiting for a phone number.
    Returns (is_allowed, remaining_seconds).
    """
    redis_client = _get_redis_client()
    if not redis_client:
        return True, 0  # Allow if Redis is unavailable
    
    # Key: otp_attempts:{purpose}:{phone_number}
    key = f"otp_attempts:{purpose}:{phone_number}"
    
    # Get current attempts
    attempts = redis_client.get(key)
    if attempts is None:
        return True, 0
    
    attempts = int(attempts)
    max_attempts = 5  # Max 5 attempts per 10 minutes
    
    if attempts >= max_attempts:
        # Check TTL
        ttl = redis_client.ttl(key)
        return False, ttl if ttl > 0 else 600
    
    return True, 0


def _record_otp_attempt(phone_number: str, purpose: str, failed: bool = True):
    """Record an OTP attempt (successful or failed)."""
    redis_client = _get_redis_client()
    if not redis_client:
        return
    
    key = f"otp_attempts:{purpose}:{phone_number}"
    
    if failed:
        # Increment attempts
        pipe = redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, 600)  # 10 minutes
        pipe.execute()
    else:
        # Clear on success
        redis_client.delete(key)
from apps.services.models import CommonIssuePrice
from .models import User, CarMake, OTPCode
from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
    ProfileSerializer,
    CarMakeSerializer,
    ProviderPublicSerializer,
)

logger = logging.getLogger("apps.users")


# ──────────────────────────────── Auth ────────────────────────────────


class RegisterView(APIView):
    """Register a new Driver or Provider account."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        refresh = RefreshToken.for_user(user)

        return success_response(
            data={
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": {
                    "id": user.id,
                    "phone_number": user.phone_number,
                    "full_name": user.full_name,
                    "role": user.role,
                    "is_verified": user.is_verified,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate with phone + password → JWT tokens."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        refresh = RefreshToken.for_user(user)

        from apps.users.serializers import ProfileSerializer

        return success_response(data={
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": ProfileSerializer(user).data,
        })


class LogoutView(APIView):
    """Blacklist the refresh token to log out."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            return success_response(data={"message": "Logged out successfully."})
        except Exception:
            return error_response("Invalid token.", status=status.HTTP_400_BAD_REQUEST)


class TokenRefreshView(BaseTokenRefreshView):
    """Refresh access token using refresh token."""

    pass


class OTPRequestView(APIView):
    """Send an OTP to a phone number."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data["phone_number"]
        purpose = serializer.validated_data["purpose"]

        code = str(random.randint(100000, 999999))

        OTPCode.objects.filter(
            phone_number=phone, purpose=purpose, is_used=False,
        ).update(is_used=True)

        OTPCode.objects.create(
            phone_number=phone,
            code=code,
            purpose=purpose,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        # Structured logging for the OTP (replaces SMS for now)
        logger.info(
            "\n" + "="*50 +
            f"\n[OTP] Purpose: {purpose.upper()}"
            f"\n[OTP] Phone:   {phone}"
            f"\n[OTP] Code:    {code}"
            f"\n" + "="*50
        )

        return success_response(data={
            "message": f"OTP sent to {phone}.",
        })


class OTPVerifyView(APIView):
    """Verify an OTP code with rate limiting protection."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data["phone_number"]
        code = serializer.validated_data["code"]
        purpose = serializer.validated_data["purpose"]

        # Check rate limiting
        is_allowed, retry_after = _check_otp_rate_limit(phone, purpose)
        if not is_allowed:
            return error_response(
                f"Too many failed attempts. Please try again in {retry_after // 60} minutes.",
                error_code="RATE_LIMITED",
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        otp = OTPCode.objects.filter(
            phone_number=phone, code=code, purpose=purpose, is_used=False,
        ).order_by("-created_at").first()

        if not otp:
            _record_otp_attempt(phone, purpose, failed=True)
            return error_response("Invalid OTP code.", status=status.HTTP_400_BAD_REQUEST)

        if otp.is_expired:
            _record_otp_attempt(phone, purpose, failed=True)
            return error_response("OTP has expired.", status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save(update_fields=["is_used"])
        
        # Clear rate limit on success
        _record_otp_attempt(phone, purpose, failed=False)

        if purpose == OTPCode.Purpose.REGISTRATION:
            try:
                user = User.objects.get(phone_number=phone)
                user.is_verified = True
                user.save(update_fields=["is_verified"])
            except User.DoesNotExist:
                pass

        return success_response(data={"message": "OTP verified successfully."})


class PasswordResetRequestView(APIView):
    """Request a password reset OTP."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone_number"]

        msg = "If the phone number is registered, an OTP will be sent."

        if not User.objects.filter(phone_number=phone).exists():
            return success_response(data={"message": msg})

        code = str(random.randint(100000, 999999))
        OTPCode.objects.create(
            phone_number=phone,
            code=code,
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        # Structured logging for the OTP
        logger.info(
            "\n" + "="*50 +
            "\n[OTP] Purpose: PASSWORD_RESET"
            f"\n[OTP] Phone:   {phone}"
            f"\n[OTP] Code:    {code}"
            f"\n" + "="*50
        )

        return success_response(data={
            "message": msg,
        })


class PasswordResetConfirmView(APIView):
    """Reset password after OTP verification."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data["phone_number"]
        code = serializer.validated_data["code"]
        new_password = serializer.validated_data["new_password"]

        otp = OTPCode.objects.filter(
            phone_number=phone,
            code=code,
            purpose=OTPCode.Purpose.PASSWORD_RESET,
            is_used=False,
        ).order_by("-created_at").first()

        if not otp or otp.is_expired:
            return error_response("Invalid or expired OTP.", status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(phone_number=phone)
            user.set_password(new_password)
            user.save(update_fields=["password"])
            otp.is_used = True
            otp.save(update_fields=["is_used"])
            return success_response(data={"message": "Password reset successful."})
        except User.DoesNotExist:
            return error_response("User not found.", status=status.HTTP_404_NOT_FOUND)


# ──────────────────────────────── Profile ────────────────────────────────


class ProfileView(generics.RetrieveUpdateAPIView):
    """Get or update the authenticated user's profile."""

    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class CarMakeListView(generics.ListAPIView):
    """List all active car makes for registration dropdown."""

    serializer_class = CarMakeSerializer
    permission_classes = [AllowAny]
    queryset = CarMake.objects.filter(is_active=True)
    pagination_class = None


class ProviderDetailView(generics.RetrieveAPIView):
    """Public view of a provider's profile."""

    serializer_class = ProviderPublicSerializer
    permission_classes = [IsAuthenticated]
    queryset = User.objects.filter(role=User.Role.SERVICE_PROVIDER)


class ProviderPricesView(generics.ListAPIView):
    """List a provider's standard issue prices."""

    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return CommonIssuePrice.objects.filter(provider_id=self.kwargs["pk"])

    def get_serializer_class(self):
        from apps.services.serializers import CommonIssuePriceSerializer
        return CommonIssuePriceSerializer
