"""
Chapa payment gateway utility functions.

Handles:
- Initializing payments (POST /v1/transaction/initialize)
- Verifying payments (GET /v1/transaction/verify/{tx_ref})

Docs: https://developer.chapa.co/docs/accept-payments/
"""

import logging
import uuid

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

CHAPA_BASE_URL = "https://api.chapa.co/v1"


def _get_headers():
    """Return authorization headers for Chapa API."""
    secret_key = getattr(settings, "CHAPA_SECRET_KEY", "")
    if not secret_key:
        logger.warning("CHAPA_SECRET_KEY not configured.")
    return {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }


def generate_tx_ref(prefix="RH"):
    """Generate a unique transaction reference."""
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def initialize_payment(
    amount,
    tx_ref,
    callback_url,
    return_url,
    first_name="",
    last_name="",
    email="",
    phone_number="",
    title="RoadHero Payment",
    description="",
    currency="ETB",
):
    """
    Initialize a Chapa payment.

    Returns:
        dict: {"checkout_url": "...", "tx_ref": "..."} on success.
        None on failure.
    """
    payload = {
        "amount": str(amount),
        "currency": currency,
        "tx_ref": tx_ref,
        "callback_url": callback_url,
        "return_url": return_url,
        "first_name": first_name,
        "last_name": last_name,
        "email": email or "noreply@roadhero.et",
        "phone_number": phone_number,
        "customization[title]": title,
        "customization[description]": description,
    }

    try:
        resp = requests.post(
            f"{CHAPA_BASE_URL}/transaction/initialize",
            json=payload,
            headers=_get_headers(),
            timeout=30,
        )
        data = resp.json()

        if resp.status_code == 200 and data.get("status") == "success":
            checkout_url = data.get("data", {}).get("checkout_url", "")
            logger.info(f"Chapa payment initialized: tx_ref={tx_ref}")
            return {"checkout_url": checkout_url, "tx_ref": tx_ref}
        else:
            logger.error(f"Chapa init failed: {data}")
            return None
    except Exception as e:
        logger.error(f"Chapa init exception: {e}")
        return None


def verify_payment(tx_ref):
    """
    Verify a Chapa payment by transaction reference.

    Returns:
        dict: Full Chapa response data on success.
        None on failure or unverified.
    """
    try:
        resp = requests.get(
            f"{CHAPA_BASE_URL}/transaction/verify/{tx_ref}",
            headers=_get_headers(),
            timeout=30,
        )
        data = resp.json()

        if resp.status_code == 200 and data.get("status") == "success":
            logger.info(f"Chapa payment verified: tx_ref={tx_ref}")
            return data.get("data", {})
        else:
            logger.warning(f"Chapa verify failed: {data}")
            return None
    except Exception as e:
        logger.error(f"Chapa verify exception: {e}")
        return None
