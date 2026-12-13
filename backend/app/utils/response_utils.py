"""
Reusable helpers for constructing standardized API responses.

Keeping this logic in one place means every route builds its
success/error payloads the same way, instead of hand-assembling
dicts inline.
"""

from typing import Any, Optional


def build_success_response(message: str, data: Optional[Any] = None) -> dict:
    """
    Builds a standardized success response dictionary matching
    the SuccessResponse schema shape.
    """
    return {
        "success": True,
        "message": message,
        "data": data,
    }


def build_error_response(message: str, details: Optional[Any] = None) -> dict:
    """
    Builds a standardized error response dictionary matching
    the ErrorResponse schema shape.
    """
    return {
        "success": False,
        "message": message,
        "details": details,
    }
