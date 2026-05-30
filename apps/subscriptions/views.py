"""
Subscription and payment views — Chapa integration.
"""

import uuid
import logging

from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from rest_framework import generics, status, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsProvider
from .models import SubscriptionPlan, PaymentRecord

logger = logging.getLogger(__name__)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ["id", "name", "price", "duration_days", "description", "features"]


class PaymentRecordSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)

    class Meta:
        model = PaymentRecord
        fields = [
            "id", "plan", "amount", "currency", "status",
            "chapa_tx_ref", "subscription_start", "subscription_end",
            "created_at",
        ]


class InitiatePaymentView(APIView):
    """Initiate a Chapa payment for a subscription plan."""

    permission_classes = [IsAuthenticated, IsProvider]

    def post(self, request):
        plan_id = request.data.get("plan_id")
        if not plan_id:
            return Response(
                {"success": False, "message": "plan_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = SubscriptionPlan.objects.get(id=plan_id, is_active=True)
        except SubscriptionPlan.DoesNotExist:
            return Response(
                {"success": False, "message": "Plan not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        tx_ref = f"roadhero-{uuid.uuid4().hex[:12]}"

        # Create payment record
        payment = PaymentRecord.objects.create(
            provider=request.user,
            plan=plan,
            amount=plan.price,
            chapa_tx_ref=tx_ref,
        )

        # Call Chapa API
        try:
            import requests as http_requests

            chapa_response = http_requests.post(
                "https://api.chapa.co/v1/transaction/initialize",
                headers={
                    "Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "amount": str(plan.price),
                    "currency": "ETB",
                    "tx_ref": tx_ref,
                    "callback_url": request.build_absolute_uri("/api/v1/subscriptions/webhook/"),
                    "return_url": request.data.get("return_url", ""),
                    "first_name": request.user.full_name.split()[0] if request.user.full_name else "",
                    "last_name": " ".join(request.user.full_name.split()[1:]) if request.user.full_name else "",
                    "phone_number": request.user.phone_number,
                },
                timeout=15,
            )

            if chapa_response.status_code == 200:
                data = chapa_response.json()
                checkout_url = data.get("data", {}).get("checkout_url", "")
                payment.chapa_checkout_url = checkout_url
                payment.chapa_response = data
                payment.save()

                return Response(
                    {
                        "success": True,
                        "data": {
                            "checkout_url": checkout_url,
                            "tx_ref": tx_ref,
                        },
                    },
                    status=status.HTTP_200_OK,
                )
            else:
                payment.status = PaymentRecord.Status.FAILED
                payment.chapa_response = chapa_response.json()
                payment.save()
                return Response(
                    {"success": False, "message": "Payment initialization failed."},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

        except Exception as e:
            logger.error(f"Chapa API error: {e}")
            payment.status = PaymentRecord.Status.FAILED
            payment.save()
            return Response(
                {"success": False, "message": "Payment service unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class ChapaWebhookView(APIView):
    """Handle Chapa payment webhook callbacks."""

    permission_classes = [AllowAny]

    def post(self, request):
        import hashlib
        import hmac as hmac_lib
        from django.conf import settings as django_settings

        webhook_secret = getattr(django_settings, "CHAPA_WEBHOOK_SECRET", "")
        if webhook_secret:
            signature = request.headers.get("Chapa-Signature", "")
            expected = hmac_lib.new(
                webhook_secret.encode("utf-8"),
                request.body,
                hashlib.sha256,
            ).hexdigest()
            if not hmac_lib.compare_digest(signature, expected):
                logger.warning("Subscription webhook: invalid Chapa signature rejected.")
                return Response(status=status.HTTP_403_FORBIDDEN)

        tx_ref = request.data.get("tx_ref") or request.data.get("trx_ref")
        event_status = request.data.get("status", "").lower()

        if not tx_ref:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        try:
            payment = PaymentRecord.objects.get(chapa_tx_ref=tx_ref)
        except PaymentRecord.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if event_status == "success":
            payment.status = PaymentRecord.Status.COMPLETED
            now = timezone.now()
            payment.subscription_start = now
            payment.subscription_end = now + timedelta(days=payment.plan.duration_days)
            payment.save()

            # Update provider subscription status
            profile = payment.provider.provider_profile
            profile.subscription_status = "ACTIVE"
            profile.subscription_end_date = payment.subscription_end
            profile.save(update_fields=["subscription_status", "subscription_end_date"])

        elif event_status in ("failed", "cancelled"):
            payment.status = PaymentRecord.Status.FAILED
            payment.save()

        return Response({"status": "ok"}, status=status.HTTP_200_OK)


class SubscriptionStatusView(APIView):
    """Get current subscription status for the provider."""

    permission_classes = [IsAuthenticated, IsProvider]

    def get(self, request):
        profile = getattr(request.user, "provider_profile", None)
        if not profile:
            return Response(
                {"success": False, "message": "Provider profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "success": True,
                "data": {
                    "subscription_status": profile.subscription_status,
                    "subscription_end_date": profile.subscription_end_date,
                    "is_active": profile.is_subscription_active,
                },
            },
            status=status.HTTP_200_OK,
        )


class PaymentHistoryView(generics.ListAPIView):
    """List payment history for the provider."""

    serializer_class = PaymentRecordSerializer
    permission_classes = [IsAuthenticated, IsProvider]

    def get_queryset(self):
        return PaymentRecord.objects.filter(
            provider=self.request.user
        ).select_related("plan")
