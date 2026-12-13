"""
Root route.

Provides a simple GET / endpoint so hitting the base URL confirms
the API is alive and returns basic identifying info, rather than
a bare 404.
"""

from fastapi import APIRouter, status

from app.config.settings import get_settings
from app.schemas.response_schema import SuccessResponse
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["Root"])
settings = get_settings()


@router.get(
    "/",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Root endpoint",
)
async def read_root() -> dict:
    """Returns basic API information."""
    return build_success_response(
        message="Welcome to the WhatsApp AI Bot Backend API.",
        data={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "docs_url": "/docs",
        },
    )
