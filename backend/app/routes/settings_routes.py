"""AI settings of the current business (read: any member; change: owner/admin)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.db.session import get_db
from app.schemas.app_setting_schema import SettingsResponse, SettingUpdateRequest
from app.schemas.response_schema import SuccessResponse
from app.services.app_setting_service import KNOWN_KEYS, AppSettingService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SuccessResponse[SettingsResponse])
async def get_settings_route(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    values = await AppSettingService(db, tenant.business_id).get_all()
    return build_success_response(message="Settings retrieved.", data=SettingsResponse(settings=values))


@router.put("/{key}", response_model=SuccessResponse[dict])
async def update_setting_route(key: str, payload: SettingUpdateRequest, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    if key not in KNOWN_KEYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown setting key: {key}")
    new_value = await AppSettingService(db, tenant.business_id).set_value(key, payload.value)
    return build_success_response(message="Setting updated.", data={"key": key, "value": new_value})
