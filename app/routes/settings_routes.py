from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_admin
from app.db.session import get_db
from app.schemas.app_setting_schema import SettingsResponse, SettingUpdateRequest
from app.schemas.response_schema import SuccessResponse
from app.services.app_setting_service import KNOWN_KEYS, AppSettingService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SuccessResponse[SettingsResponse])
async def get_settings_route(
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    service = AppSettingService(db)
    values = await service.get_all()
    return build_success_response(message="Settings retrieved.", data=SettingsResponse(settings=values))


@router.put("/{key}", response_model=SuccessResponse[dict])
async def update_setting_route(
    key: str,
    payload: SettingUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    if key not in KNOWN_KEYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown setting key: {key}")
    service = AppSettingService(db)
    new_value = await service.set_value(key, payload.value)
    return build_success_response(message="Setting updated.", data={"key": key, "value": new_value})
