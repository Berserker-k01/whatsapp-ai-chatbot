"""
WhatsApp-specific exceptions.

These extend the app's existing AppBaseException hierarchy (from
app.core.exceptions) so the same global error-handling middleware
from Phase 1 automatically produces consistent JSON error responses
-- no new exception handling wiring needed.
"""

from typing import Any, Optional

from app.core.exceptions import AppBaseException


class WebhookVerificationError(AppBaseException):
    """Raised when Meta's GET webhook verification handshake fails."""

    def __init__(self, message: str = "Webhook verification failed.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=403, details=details)


class SignatureVerificationError(AppBaseException):
    """Raised when an incoming webhook's X-Hub-Signature-256 header doesn't match."""

    def __init__(self, message: str = "Webhook signature verification failed.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=401, details=details)


class WhatsAppAPIError(AppBaseException):
    """Raised when a call to Meta's Graph API fails (non-2xx response)."""

    def __init__(self, message: str = "WhatsApp Cloud API request failed.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=502, details=details)


class InvalidWebhookPayloadError(AppBaseException):
    """Raised when an incoming webhook body doesn't match Meta's expected structure."""

    def __init__(self, message: str = "Invalid webhook payload.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=400, details=details)
