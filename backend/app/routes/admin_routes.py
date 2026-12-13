"""Super admin: the whole platform (every business, every account)."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_super_admin
from app.auth.schemas import AccountRead, BusinessRead
from app.core.constants import CreditReason
from app.core.exceptions import BadRequestException, NotFoundException
from app.db.session import get_db
from app.models.account import Account
from app.schemas.response_schema import SuccessResponse
from app.schemas.saas_schema import (
    AdminAccountPage,
    AdminAccountRow,
    AdminAccountUpdate,
    AdminBusinessCreate,
    AdminBusinessDetail,
    AdminBusinessPage,
    AdminBusinessRow,
    AdminBusinessUpdate,
    CreditAdjustRequest,
    CreditTransactionRead,
)
from app.services.account_service import AccountService
from app.services.analytics_service import AnalyticsService
from app.services.business_service import BusinessService
from app.services.credit_service import CreditService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/admin", tags=["Super admin"])


@router.get("/overview", response_model=SuccessResponse[dict])
async def platform_overview(admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    service = AnalyticsService(db)
    data = await service.platform_overview()
    data["messages_timeseries"] = await service.get_messages_timeseries(days=14)
    return build_success_response(message="Platform overview retrieved.", data=data)


@router.get("/businesses", response_model=SuccessResponse[AdminBusinessPage])
async def list_businesses(
    search: str = Query(default="", max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin: Account = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await BusinessService(db).list_with_stats(search=search, limit=limit, offset=offset)
    items = [
        AdminBusinessRow(
            **BusinessRead.model_validate(r["business"]).model_dump(),
            contacts=r["contacts"],
            conversations=r["conversations"],
            messages=r["messages"],
            team_size=r["team_size"],
            owner_email=r["owner_email"],
        )
        for r in rows
    ]
    return build_success_response(message="Businesses retrieved.", data=AdminBusinessPage(items=items, total=total, limit=limit, offset=offset))


@router.post("/businesses", response_model=SuccessResponse[BusinessRead], status_code=status.HTTP_201_CREATED)
async def create_business(payload: AdminBusinessCreate, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    business, _ = await BusinessService(db).create_with_owner(
        name=payload.name,
        owner_email=payload.owner_email,
        owner_password=payload.owner_password,
        owner_name=payload.owner_name,
        currency=payload.currency,
        language=payload.language,
        country=payload.country,
        initial_credits=payload.initial_credits,
        created_by=admin.id,
    )
    return build_success_response(message="Business created.", data=BusinessRead.model_validate(business))


@router.get("/businesses/{business_id}", response_model=SuccessResponse[AdminBusinessDetail])
async def get_business(business_id: uuid.UUID, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    business = await BusinessService(db).get(business_id)
    team = await AccountService(db).list_for_business(business_id)
    transactions, _ = await CreditService(db).list_transactions(business_id, limit=10)
    return build_success_response(
        message="Business retrieved.",
        data=AdminBusinessDetail(
            business=BusinessRead.model_validate(business),
            team=[AccountRead.model_validate(a) for a in team],
            overview=await AnalyticsService(db, business_id).get_overview(),
            transactions=[CreditTransactionRead.model_validate(t) for t in transactions],
        ),
    )


@router.patch("/businesses/{business_id}", response_model=SuccessResponse[BusinessRead])
async def update_business(
    business_id: uuid.UUID, payload: AdminBusinessUpdate, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)
) -> dict:
    service = BusinessService(db)
    fields = payload.model_dump(exclude_unset=True)
    for key in ("currency", "country"):
        if fields.get(key):
            fields[key] = fields[key].upper()
    business = await service.update(await service.get(business_id), **fields)
    return build_success_response(message="Business updated.", data=BusinessRead.model_validate(business))


@router.post("/businesses/{business_id}/credits", response_model=SuccessResponse[dict])
async def adjust_credits(
    business_id: uuid.UUID, payload: CreditAdjustRequest, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)
) -> dict:
    reason = CreditReason.TOP_UP.value if payload.amount > 0 else CreditReason.ADJUSTMENT.value
    balance = await CreditService(db).adjust(business_id, payload.amount, reason, note=payload.note, account_id=admin.id)
    return build_success_response(message="Credits updated.", data={"balance": balance})


@router.get("/accounts", response_model=SuccessResponse[AdminAccountPage])
async def list_accounts(
    search: str = Query(default="", max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin: Account = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    accounts, total = await AccountService(db).list_all(search=search, limit=limit, offset=offset)
    items = [
        AdminAccountRow(**AccountRead.model_validate(a).model_dump(), business_name=a.business.name if a.business else None)
        for a in accounts
    ]
    return build_success_response(message="Accounts retrieved.", data=AdminAccountPage(items=items, total=total, limit=limit, offset=offset))


@router.patch("/accounts/{account_id}", response_model=SuccessResponse[AccountRead])
async def update_account(
    account_id: uuid.UUID, payload: AdminAccountUpdate, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)
) -> dict:
    account = await db.get(Account, account_id)
    if account is None:
        raise NotFoundException(message="Account not found.")
    if account.id == admin.id and payload.is_active is False:
        raise BadRequestException(message="You cannot disable your own account.")
    if payload.is_active is not None:
        account.is_active = payload.is_active
    await db.commit()
    return build_success_response(message="Account updated.", data=AccountRead.model_validate(account))
