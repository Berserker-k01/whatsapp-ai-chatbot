"""
WhatsApp webhook authentication.

Two distinct security checks live here:

1. GET verification handshake -- Meta calls this once when you
   configure the webhook URL in the App Dashboard, to prove you
   control the endpoint.
2. POST signature verification -- Meta signs every webhook delivery
   with your App Secret; verifying it proves the request actually
   came from Meta and wasn't forged or tampered with in transit.

Note: this is webhook-authenticity verification, not a user-facing
authentication system -- no login, sessions, or user auth is
introduced here.
"""

import hashlib
import hmac
import logging
from typing import Optional

from app.whatsapp.constants import HUB_MODE_SUBSCRIBE, META_SIGNATURE_HEADER
from app.whatsapp.exceptions import SignatureVerificationError, WebhookVerificationError

logger = logging.getLogger("app.whatsapp.auth")


def verify_webhook_handshake(mode: Optional[str], token: Optional[str], challenge: Optional[str], expected_verify_token: str) -> str:
    """
    Validates Meta's GET webhook verification request.

    Meta calls GET /webhook?hub.mode=subscribe&hub.verify_token=...&hub.challenge=...
    once, when the webhook URL is configured in the dashboard. If
    mode and token match what we expect, we must echo back the
    challenge value exactly (as plain text) to complete verification.
    """
    if mode != HUB_MODE_SUBSCRIBE:
        raise WebhookVerificationError(
            message="Unexpected hub.mode value during webhook verification.",
            details={"mode": mode},
        )

    if not token or not hmac.compare_digest(token, expected_verify_token):
        logger.warning("Webhook verification failed: verify token mismatch.")
        raise WebhookVerificationError(message="Verify token does not match.")

    if not challenge:
        raise WebhookVerificationError(message="Missing hub.challenge value.")

    logger.info("Webhook verification handshake succeeded.")
    return challenge


def verify_meta_signature(raw_body: bytes, signature_header_value: Optional[str], app_secret: str) -> None:
    """
    Validates the X-Hub-Signature-256 header Meta attaches to every
    webhook POST request.

    Computes an HMAC-SHA256 of the raw request body using the App
    Secret, and compares it (in constant time, to avoid timing
    attacks) against the signature Meta sent. Raises
    SignatureVerificationError if they don't match.

    If app_secret is empty (not configured), verification is skipped
    with a warning -- this allows local development without a real
    Meta App Secret, but should never happen in production.
    """
    if not app_secret:
        logger.warning(
            "WHATSAPP_APP_SECRET is not configured -- skipping signature "
            "verification. This is unsafe for production."
        )
        return

    if not signature_header_value or not signature_header_value.startswith("sha256="):
        raise SignatureVerificationError(message=f"Missing or malformed {META_SIGNATURE_HEADER} header.")

    received_signature = signature_header_value.removeprefix("sha256=")
    expected_signature = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(received_signature, expected_signature):
        logger.warning("Webhook signature verification failed -- possible forged or corrupted request.")
        raise SignatureVerificationError()
