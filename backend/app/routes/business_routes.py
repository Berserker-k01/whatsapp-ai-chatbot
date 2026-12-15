"""The signed-in business: profile and WhatsApp connection, team, credits."""

import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.auth.schemas import AccountRead, BusinessReadPrivate
from app.core.constants import AccountRole
from app.db.session import get_db
from app.schemas.response_schema import SuccessResponse
from app.config.settings import get_settings
from app.schemas.saas_schema import (
    BusinessUpdate,
    CreditsPage,
    CreditTransactionRead,
    TeamMemberCreate,
    TeamMemberUpdate,
    QrStartRequest,
    QrStatus,
    QrUsage,
    WhatsAppConnectConfig,
    WhatsAppConnectRequest,
    WhatsAppConnectResult,
)
from app.services.account_service import AccountService
from app.services.business_service import BusinessService
from app.services.credit_service import CreditService
from app.services.qr_connection_service import QrConnectionService
from app.services.whatsapp_connect_service import WhatsAppConnectService, embedded_signup_enabled
from app.whatsapp.evolution_client import EvolutionError, evolution_enabled
from app.whatsapp.qr_sender import usage as qr_usage
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["Business"])
settings = get_settings()


def _private(business) -> BusinessReadPrivate:
    data = BusinessReadPrivate.model_validate(business)
    data.whatsapp_access_token_set = bool(business.whatsapp_access_token)
    return data


@router.get("/business", response_model=SuccessResponse[BusinessReadPrivate])
async def get_business(tenant: Tenant = Depends(get_tenant)) -> dict:
    return build_success_response(message="Business retrieved.", data=_private(tenant.business))


@router.patch("/business", response_model=SuccessResponse[BusinessReadPrivate])
async def update_business(payload: BusinessUpdate, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if "currency" in fields and fields["currency"]:
        fields["currency"] = fields["currency"].upper()
    if "country" in fields and fields["country"]:
        fields["country"] = fields["country"].upper()
    # Empty strings clear the WhatsApp connection fields.
    for key in ("whatsapp_phone_number_id", "whatsapp_business_account_id", "whatsapp_access_token"):
        if key in fields:
            fields[key] = (fields[key] or "").strip() or None
    business = await BusinessService(db).update(tenant.business, **fields)
    return build_success_response(message="Business updated.", data=_private(business))


# ---- WhatsApp connection ----

@router.get("/whatsapp/connect/config", response_model=SuccessResponse[WhatsAppConnectConfig])
async def whatsapp_connect_config(tenant: Tenant = Depends(get_tenant)) -> dict:
    """What the dashboard needs to open Meta's Embedded Signup popup, and the shared number's details."""
    return build_success_response(
        message="WhatsApp connection settings.",
        data=WhatsAppConnectConfig(
            embedded_signup=embedded_signup_enabled(),
            app_id=settings.meta_app_id or None,
            config_id=settings.meta_es_config_id or None,
            graph_version=settings.whatsapp_api_version,
            shared_number=re.sub(r"\D", "", settings.whatsapp_shared_number or "") or None,
            shared_campaigns=settings.shared_number_campaigns,
            qr_enabled=evolution_enabled(),
        ),
    )


@router.post("/whatsapp/connect", response_model=SuccessResponse[WhatsAppConnectResult])
async def whatsapp_connect(payload: WhatsAppConnectRequest, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Finishes Embedded Signup: the business now answers on its own number."""
    business, warnings = await WhatsAppConnectService(db).connect(
        tenant.business,
        code=payload.code,
        phone_number_id=payload.phone_number_id,
        waba_id=payload.waba_id,
        coexistence=payload.coexistence,
    )
    return build_success_response(message="WhatsApp connected.", data=WhatsAppConnectResult(business=_private(business), warnings=warnings))


@router.post("/whatsapp/disconnect", response_model=SuccessResponse[BusinessReadPrivate])
async def whatsapp_disconnect(tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Goes back to the shared Wasell number."""
    business = await WhatsAppConnectService(db).disconnect(tenant.business)
    return build_success_response(message="WhatsApp disconnected.", data=_private(business))


# ---- WhatsApp linked by QR code (Evolution API, unofficial) ----

async def _qr_status(db: AsyncSession, business, live: dict) -> QrStatus:
    return QrStatus(
        state=business.evo_state,
        number=business.evo_number,
        qr=live.get("qr"),
        pairing_code=live.get("pairing_code"),
        usage=QrUsage(**await qr_usage(db, business)) if business.evo_instance else None,
        contact_window_hours=settings.qr_contact_window_hours,
    )


@router.get("/whatsapp/qr", response_model=SuccessResponse[QrStatus])
async def whatsapp_qr_status(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    """Link state of the QR-linked number, with a fresh QR code while the phone is not linked yet."""
    business = tenant.business
    live: dict = {}
    if business.evo_instance and evolution_enabled():
        try:
            live = await QrConnectionService(db).code(business)
        except EvolutionError:
            live = {}  # Gateway unreachable: show the last known state.
    return build_success_response(message="QR connection status.", data=await _qr_status(db, business, live))


@router.post("/whatsapp/qr/start", response_model=SuccessResponse[QrStatus])
async def whatsapp_qr_start(payload: QrStartRequest, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Creates the link (risks accepted) and returns the QR code to scan with the phone."""
    business = tenant.business
    live = await QrConnectionService(db).start(business, payload.accept_risks)
    return build_success_response(message="Scan the QR code with WhatsApp.", data=await _qr_status(db, business, live))


@router.post("/whatsapp/qr/disconnect", response_model=SuccessResponse[BusinessReadPrivate])
async def whatsapp_qr_disconnect(tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Unlinks the phone and goes back to the shared Wasell number."""
    business = await QrConnectionService(db).disconnect(tenant.business)
    return build_success_response(message="WhatsApp QR link removed.", data=_private(business))


# ---- Team ----

@router.get("/team", response_model=SuccessResponse[list[AccountRead]])
async def list_team(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    members = await AccountService(db).list_for_business(tenant.business_id)
    return build_success_response(message="Team retrieved.", data=[AccountRead.model_validate(m) for m in members])


@router.post("/team", response_model=SuccessResponse[AccountRead], status_code=status.HTTP_201_CREATED)
async def add_team_member(payload: TeamMemberCreate, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    member = await AccountService(db).create(
        email=payload.email, password=payload.password, full_name=payload.full_name, role=payload.role, business_id=tenant.business_id
    )
    return build_success_response(message="Team member added.", data=AccountRead.model_validate(member))


@router.patch("/team/{account_id}", response_model=SuccessResponse[AccountRead])
async def update_team_member(
    account_id: uuid.UUID, payload: TeamMemberUpdate, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    member = await AccountService(db).get_in_business(account_id, tenant.business_id)
    if member.role == AccountRole.OWNER.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="The owner's role and status cannot be changed")
    if member.id == tenant.account.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot disable your own account")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(member, key, value)
    await db.commit()
    return build_success_response(message="Team member updated.", data=AccountRead.model_validate(member))


@router.delete("/team/{account_id}", response_model=SuccessResponse[None])
async def remove_team_member(account_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    member = await AccountService(db).get_in_business(account_id, tenant.business_id)
    if member.role == AccountRole.OWNER.value or member.id == tenant.account.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The owner and your own account cannot be removed")
    await db.delete(member)
    await db.commit()
    return build_success_response(message="Team member removed.")


# ---- Credits ----

@router.get("/credits", response_model=SuccessResponse[CreditsPage])
async def get_credits(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    items, total = await CreditService(db).list_transactions(tenant.business_id, limit=limit, offset=offset)
    await db.refresh(tenant.business)
    return build_success_response(
        message="Credits retrieved.",
        data=CreditsPage(
            balance=tenant.business.total_credits,
            plan_credits=tenant.business.total_credits - tenant.business.credits_balance,
            extra_credits=tenant.business.credits_balance,
            items=[CreditTransactionRead.model_validate(t) for t in items],
            total=total,
            limit=limit,
            offset=offset,
        ),
    )
