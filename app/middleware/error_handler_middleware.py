"""
Centralized exception handling.

Registers exception handlers on the FastAPI app so every error --
whether a custom AppBaseException, a request validation error, or
an unexpected/unhandled exception -- results in a consistent JSON
error response instead of a raw stack trace or inconsistent shape.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.exceptions import AppBaseException
from app.utils.response_utils import build_error_response

logger = logging.getLogger("app.errors")


def register_exception_handlers(app: FastAPI) -> None:
    """
    Attaches all global exception handlers to the given FastAPI app.
    Called once from main.py during app creation.
    """

    @app.exception_handler(AppBaseException)
    async def handle_app_exception(request: Request, exc: AppBaseException) -> JSONResponse:
        """Handles all custom application exceptions."""
        logger.warning("Handled application exception: %s", exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_response(message=exc.message, details=exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Handles Pydantic/FastAPI request validation failures."""
        logger.warning("Request validation failed: %s", exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=build_error_response(
                message="Request validation failed.",
                details=exc.errors(),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        """
        Catch-all for any exception not explicitly handled above.
        Prevents raw stack traces from ever reaching the client.
        """
        logger.exception("Unhandled exception occurred")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_response(message="An unexpected internal server error occurred."),
        )
