from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_admin
from app.db.session import get_db
from app.schemas.response_schema import SuccessResponse
from app.services.analytics_service import AnalyticsService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=SuccessResponse[dict])
async def get_overview(
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    service = AnalyticsService(db)
    data = await service.get_overview()
    return build_success_response(message="Analytics overview retrieved.", data=data)


@router.get("/messages-timeseries", response_model=SuccessResponse[list])
async def get_messages_timeseries(
    days: int = Query(default=7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    service = AnalyticsService(db)
    data = await service.get_messages_timeseries(days=days)
    return build_success_response(message="Message timeseries retrieved.", data=data)


@router.get("/most-active-users", response_model=SuccessResponse[list])
async def get_most_active_users(
    limit: int = Query(default=5, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    service = AnalyticsService(db)
    data = await service.get_most_active_users(limit=limit)
    return build_success_response(message="Most active users retrieved.", data=data)
