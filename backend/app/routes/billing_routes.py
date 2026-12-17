"""Buying credits online (Tchin): the packs on sale, starting a payment, and the purchase history."""

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.db.session import get_db
from app.payments.tchin import tchin_env
from app.schemas.response_schema import SuccessResponse
from app.payments.tchin import MAX_AMOUNT, MIN_AMOUNT, tchin_enabled
from app.services.credit_purchase_service import CreditPurchaseService, credit_packs
from app.services.subscription_service import SubscriptionService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/billing", tags=["Billing"])


class CreditPackRead(BaseModel):
    id: str
    credits: int
    amount: int
    currency: str = "XOF"


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    price: int
    credits: int
    period_days: int
    is_active: bool = True
    sort_order: int = 0


class SubscriptionRead(BaseModel):
    status: str
    plan_id: Optional[uuid.UUID] = None
    plan_name: Optional[str] = None
    plan_credits: int
    plan_quota: Optional[int] = None
    extra_credits: int
    total_credits: int
    started_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    days_left: Optional[int] = None
    renew_soon: bool
    ai_paused: bool


class BillingConfig(BaseModel):
    # Online payment (Tchin) configured: plans and packs can be paid on the page.
    enabled: bool
    env: str
    plans: List[PlanRead]
    packs: List[CreditPackRead]
    subscription: SubscriptionRead


class SubscriptionCreate(BaseModel):
    plan_id: uuid.UUID


class PurchaseCreate(BaseModel):
    pack_id: str = Field(min_length=1, max_length=20)


class PurchaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    token: Optional[str] = None
    kind: str = "pack"
    provider: str = "tchin"
    plan_id: Optional[uuid.UUID] = None
    credits: int
    amount: int
    currency: str
    env: str
    status: str
    method: Optional[str] = None
    paid_amount: Optional[int] = None
    fail_reason: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class PurchaseStarted(BaseModel):
    purchase: PurchaseRead
    token: str
    payment_url: str


class PurchaseState(BaseModel):
    purchase: PurchaseRead
    balance: int


@router.get("/config", response_model=SuccessResponse[BillingConfig])
async def billing_config(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    service = SubscriptionService(db)
    await db.refresh(tenant.business)
    enabled = tchin_enabled()
    # Plans on sale: active ones with a price Tchin accepts (a 0 F plan is assigned by the admin only).
    plans = [PlanRead.model_validate(p) for p in await service.list_plans(active_only=True) if MIN_AMOUNT <= p.price <= MAX_AMOUNT]
    packs = [CreditPackRead(id=p.id, credits=p.credits, amount=p.amount) for p in credit_packs()] if enabled else []
    state = await service.state(tenant.business)
    return build_success_response(
        message="Billing configuration.",
        data=BillingConfig(enabled=enabled, env=tchin_env(), plans=plans, packs=packs, subscription=SubscriptionRead(**state.__dict__)),
    )


@router.post("/subscriptions", response_model=SuccessResponse[PurchaseStarted], status_code=201)
async def start_subscription(payload: SubscriptionCreate, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """Pays one period of a plan: subscribe, renew, or change plan."""
    purchase, payment_url = await CreditPurchaseService(db).start_subscription(tenant.business, tenant.account.id, payload.plan_id)
    return build_success_response(
        message="Payment created.",
        data=PurchaseStarted(purchase=PurchaseRead.model_validate(purchase), token=purchase.token or "", payment_url=payment_url),
    )


@router.post("/purchases", response_model=SuccessResponse[PurchaseStarted], status_code=201)
async def start_purchase(payload: PurchaseCreate, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    purchase, payment_url = await CreditPurchaseService(db).start(tenant.business, tenant.account.id, payload.pack_id)
    return build_success_response(
        message="Payment created.",
        data=PurchaseStarted(purchase=PurchaseRead.model_validate(purchase), token=purchase.token or "", payment_url=payment_url),
    )


@router.get("/purchases", response_model=SuccessResponse[List[PurchaseRead]])
async def list_purchases(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    items = await CreditPurchaseService(db).recent(tenant.business_id)
    return build_success_response(message="Purchases retrieved.", data=[PurchaseRead.model_validate(p) for p in items])


@router.post("/purchases/{purchase_id}/refresh", response_model=SuccessResponse[PurchaseState])
async def refresh_purchase(purchase_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    """Checks the payment with Tchin now (after the payment sheet closes, or on the return page)."""
    service = CreditPurchaseService(db)
    purchase = await service.refresh(await service.get(tenant.business_id, purchase_id))
    await db.refresh(tenant.business)
    return build_success_response(
        message="Purchase checked.", data=PurchaseState(purchase=PurchaseRead.model_validate(purchase), balance=tenant.business.total_credits)
    )
