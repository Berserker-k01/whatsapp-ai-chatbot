"""
Custom application exceptions.

Defining our own exception hierarchy lets route/service code raise
meaningful, typed errors (instead of generic Exception) which the
error-handling middleware can catch and convert into consistent
JSON responses.
"""

from typing import Any, Optional


class AppBaseException(Exception):
    """
    Base class for all custom application exceptions.

    Every custom exception carries an HTTP status code and a
    human-readable message so the middleware can build a response
    without needing to know the exception's specific type.
    """

    def __init__(
        self,
        message: str = "An unexpected error occurred.",
        status_code: int = 500,
        details: Optional[Any] = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundException(AppBaseException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Resource not found.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=404, details=details)


class BadRequestException(AppBaseException):
    """Raised when the client sends an invalid or malformed request."""

    def __init__(self, message: str = "Bad request.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=400, details=details)


class ServiceUnavailableException(AppBaseException):
    """Raised when a dependent service/component is not ready or reachable."""

    def __init__(self, message: str = "Service unavailable.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=503, details=details)


class ConflictException(AppBaseException):
    """Raised when a request conflicts with existing data (e.g. duplicate unique field)."""

    def __init__(self, message: str = "Resource already exists.", details: Optional[Any] = None) -> None:
        super().__init__(message=message, status_code=409, details=details)
