"""
AI-specific exceptions.

Extends the app's existing AppBaseException hierarchy so the same
global error-handling middleware from Phase 1 produces consistent
JSON error responses if this ever surfaces through an HTTP route.
"""

from typing import Any, Optional

from app.core.exceptions import AppBaseException


class AIGenerationError(AppBaseException):
    """Raised when the Gemini API call fails or returns no usable text."""

    def __init__(self, message: str = "AI reply generation failed.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=502, details=details)
