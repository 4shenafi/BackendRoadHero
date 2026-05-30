"""
Payment service — handles Chapa integration, escrow, and commissions.

Supports: Chapa, Telebirr (future), CBE (future), Cash.
"""

import logging
from decimal import Decimal
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.models import AuditLog, CommissionRule
from apps.services.models import DriverPayment

logger = logging.getLogger(__name__)


class PaymentService:
    """Centralised payment business logic."""

    # ── Escrow Flow ──────────────────────────────────────────

    @staticmethod
    @transaction.atomic
    def create_payment_hold(
        service_request,
        quote,
        method: str = DriverPayment.Method.CHAPA,
    ) -> Optional[DriverPayment]:
        """
        Create a payment record in HOLD status on quote approval.
        For Chapa: initializes a Chapa checkout.
        For Cash: records a pending cash-on-completion payment.
        """
        amount = quote.total_amount
        commission = PaymentService.calculate_commission(amount, method)
        provider_payout = amount - commission

        payment = DriverPayment.objects.create(
            service_request=service_request,
            quote=quote,
            driver=service_request.driver,
            provider=service_request.provider,
            amount=amount,
            commission_amount=commission,
            provider_payout=provider_payout,
            method=method,
            status=DriverPayment.Status.HOLD,
            held_at=timezone.now(),
        )

        if method == DriverPayment.Method.CHAPA:
            PaymentService._init_chapa_hold(payment)

        logger.info(
            f"Payment #{payment.pk} created: {amount} ETB "
            f"(commission: {commission}, payout: {provider_payout})"
        )
        return payment

    @staticmethod
    @transaction.atomic
    def release_escrow(payment: DriverPayment):
        """Release held funds to provider on job completion confirmation."""
        if payment.status != DriverPayment.Status.HOLD:
            logger.warning(f"Payment #{payment.pk} not in HOLD state, skipping release.")
            return

        payment.status = DriverPayment.Status.RELEASED
        payment.released_at = timezone.now()
        payment.save(update_fields=["status", "released_at", "updated_at"])

        AuditLog.objects.create(
            actor=None,
            action="payment.released",
            resource_type="DriverPayment",
            resource_id=payment.pk,
            new_value={
                "amount": str(payment.amount),
                "provider_payout": str(payment.provider_payout),
                "commission": str(payment.commission_amount),
            },
        )

        logger.info(f"Payment #{payment.pk} released to provider {payment.provider_id}")

    @staticmethod
    @transaction.atomic
    def process_refund(payment: DriverPayment, reason: str = ""):
        """Refund a held or completed payment via Chapa reversal."""
        if payment.status not in (
            DriverPayment.Status.HOLD,
            DriverPayment.Status.RELEASED,
            DriverPayment.Status.COMPLETED,
        ):
            logger.warning(f"Payment #{payment.pk} in {payment.status} state, cannot refund.")
            return

        payment.status = DriverPayment.Status.REFUNDED
        payment.refunded_at = timezone.now()
        payment.save(update_fields=["status", "refunded_at", "updated_at"])

        # TODO: Trigger Chapa refund API if method == CHAPA

        AuditLog.objects.create(
            actor=None,
            action="payment.refunded",
            resource_type="DriverPayment",
            resource_id=payment.pk,
            new_value={"amount": str(payment.amount), "reason": reason},
        )

        logger.info(f"Payment #{payment.pk} refunded: {payment.amount} ETB")

    # ── Commission ───────────────────────────────────────────

    @staticmethod
    def calculate_commission(amount: Decimal, payment_method: str = "") -> Decimal:
        """Find the applicable commission rule and calculate."""
        now = timezone.now()
        rules = CommissionRule.objects.filter(
            is_active=True,
            effective_from__lte=now,
            min_amount__lte=amount,
        ).order_by("-effective_from")

        for rule in rules:
            if rule.effective_to and rule.effective_to < now:
                continue
            if rule.max_amount and amount > rule.max_amount:
                continue
            if rule.payment_method and rule.payment_method != payment_method:
                continue
            return rule.calculate(amount)

        # Default: 7% for digital, 20 ETB flat for cash
        if payment_method in (DriverPayment.Method.CASH, DriverPayment.Method.MANUAL):
            return Decimal("20.00")
        return amount * Decimal("0.07")

    # ── Chapa Integration ────────────────────────────────────

    @staticmethod
    def _init_chapa_hold(payment: DriverPayment):
        """Initialize a Chapa payment intent for escrow hold."""
        from apps.core.chapa_utils import generate_tx_ref, initialize_payment

        tx_ref = generate_tx_ref("RH-JOB")
        callback_url = f"{settings.BASE_URL}/api/v1/webhooks/chapa"

        driver = payment.driver
        name_parts = driver.full_name.split() if driver.full_name else [""]

        result = initialize_payment(
            amount=payment.amount,
            tx_ref=tx_ref,
            callback_url=callback_url,
            return_url=settings.BASE_URL,
            first_name=name_parts[0],
            last_name=" ".join(name_parts[1:]) if len(name_parts) > 1 else "",
            phone_number=driver.phone_number,
            title="RoadHero Service Payment",
            description=f"Payment for Job #{payment.service_request_id}",
        )

        if result:
            payment.chapa_tx_ref = tx_ref
            payment.chapa_checkout_url = result.get("checkout_url", "")
            payment.save(update_fields=["chapa_tx_ref", "chapa_checkout_url"])
        else:
            logger.error(f"Chapa init failed for payment #{payment.pk}")
