"""
Health check route.

Exposes GET /health -- used by load balancers, uptime monitors,
and (in later phases) container orchestrators to verify the
service is running.
"""

from fastapi import APIRouter, status

from app.schemas.health_schema import HealthData
from app.schemas.response_schema import SuccessResponse
from app.services.health_service import HealthService
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=SuccessResponse[HealthData],
    status_code=status.HTTP_200_OK,
    summary="Health check",
)
async def health_check() -> dict:
    """Returns the current health status of the application."""
    health_data = HealthService.get_health_status()
    return build_success_response(
        message="Service is healthy.",
        data=health_data,
    )
