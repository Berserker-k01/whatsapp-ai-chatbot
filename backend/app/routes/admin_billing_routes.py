"""Super admin: subscription plans, each business's subscription, and the payments received."""

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_super_admin
from app.auth.schemas import BusinessRead
from app.core.exceptions import BadRequestException
from app.db.session import get_db
from app.models.account import Account
from app.models.business import Business
from app.models.credit_purchase import CreditPurchase
from app.routes.billing_routes import PlanRead, PurchaseRead, SubscriptionRead
from app.schemas.response_schema import SuccessResponse
from app.services.business_service import BusinessService
from app.services.credit_purchase_service import CreditPurchaseService
from app.services.revenue_service import RevenueService
from app.services.subscription_service import SubscriptionService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/admin", tags=["Super admin"])


class PlanWrite(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: Optional[str] = Field(default=None, max_length=255)
    # F CFA. 0 = not sold online (assigned by the admin only); otherwise Tchin's range.
    price: int = Field(ge=0, le=500_000)
    credits: int = Field(ge=1, le=10_000_000)
    period_days: int = Field(default=30, ge=1, le=366)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)


class PlanUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    description: Optional[str] = Field(default=None, max_length=255)
    price: Optional[int] = Field(default=None, ge=0, le=500_000)
    credits: Optional[int] = Field(default=None, ge=1, le=10_000_000)
    period_days: Optional[int] = Field(default=None, ge=1, le=366)
    is_active: Optional[bool] = None
    sort_order: Optional[int] = Field(default=None, ge=0, le=1000)


class SubscriptionAssign(BaseModel):
    plan_id: uuid.UUID
    periods: int = Field(default=1, ge=1, le=24)
    note: Optional[str] = Field(default=None, max_length=200)
    # F CFA received outside Tchin for all the periods (cash, transfer). 0 = offered: not counted as revenue.
    amount_received: int = Field(default=0, ge=0, le=100_000_000)


class SubscriptionExtend(BaseModel):
    days: int = Field(ge=1, le=366)


class AdminSubscription(BaseModel):
    subscription: SubscriptionRead
    business: BusinessRead
    purchases: List[PurchaseRead]


class AdminPaymentRow(PurchaseRead):
    business_id: uuid.UUID
    business_name: str


class RevenuePeriod(BaseModel):
    """Money collected in one month or one year (date = its first day)."""

    date: str
    amount: int
    subscriptions: int
    packs: int
    net: int
    count: int
    new_customers: int
    renewals: int


class RevenuePlanSlice(BaseModel):
    plan_id: Optional[uuid.UUID] = None
    name: str
    price: int
    period_days: int
    active: int
    paying: int
    mrr: int
    collected: int


class RevenueCustomer(BaseModel):
    business_id: uuid.UUID
    business_name: str
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    country: Optional[str] = None
    business_status: str
    joined_at: Optional[datetime] = None
    subscription_status: str
    plan_id: Optional[uuid.UUID] = None
    plan_name: Optional[str] = None
    started_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    days_left: Optional[int] = None
    renew_soon: bool
    monthly_equivalent: int
    source: str  # paying, former, complimentary, test, none
    paid_all: int
    paid_year: int
    paid_month: int
    paid_subscriptions: int
    paid_packs: int
    net: int
    purchase_count: int
    test_paid: int
    last_paid_at: Optional[datetime] = None
    last_method: Optional[str] = None
    credits_left: int
    ai_replies_30d: int


class RevenueSnapshot(BaseModel):
    currency: str
    month: str
    year: int
    collected_month: int
    collected_prev_month: int
    collected_year: int
    collected_all: int
    collected_subscriptions: int
    collected_packs: int
    collected_manual: int
    fees_all: int
    fees_unknown: int
    net_all: int
    test_collected: int
    mrr: int
    arr: int
    arpu: int
    average_collected: int
    total_customers: int
    ever_paid_customers: int
    paying_customers: int
    conversion_pct: float
    new_customers_month: int
    lost_customers_month: int
    churn_pct: float
    active_subscriptions: int
    active_complimentary: int
    expired_subscriptions: int
    never_subscribed: int
    expiring_soon: int
    due_30d: int
    unfinished_payments_30d: int
    months: List[RevenuePeriod]
    years: List[RevenuePeriod]
    by_plan: List[RevenuePlanSlice]
    customers: List[RevenueCustomer]


def _check_price(price: int) -> None:
    if 0 < price < 100:
        raise BadRequestException(message="Price: 0 (not sold online) or 100 F CFA and more.")


# ---- Plans ----

@router.get("/plans", response_model=SuccessResponse[List[PlanRead]])
async def list_plans(admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    plans = await SubscriptionService(db).list_plans()
    return build_success_response(message="Plans retrieved.", data=[PlanRead.model_validate(p) for p in plans])


@router.post("/plans", response_model=SuccessResponse[PlanRead], status_code=status.HTTP_201_CREATED)
async def create_plan(payload: PlanWrite, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    _check_price(payload.price)
    plan = await SubscriptionService(db).create_plan(**payload.model_dump())
    return build_success_response(message="Plan created.", data=PlanRead.model_validate(plan))


@router.patch("/plans/{plan_id}", response_model=SuccessResponse[PlanRead])
async def update_plan(plan_id: uuid.UUID, payload: PlanUpdate, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if fields.get("price") is not None:
        _check_price(fields["price"])
    service = SubscriptionService(db)
    plan = await service.update_plan(await service.get_plan(plan_id), **fields)
    return build_success_response(message="Plan updated.", data=PlanRead.model_validate(plan))


@router.delete("/plans/{plan_id}", response_model=SuccessResponse[dict])
async def delete_plan(plan_id: uuid.UUID, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    service = SubscriptionService(db)
    await service.delete_plan(await service.get_plan(plan_id))
    return build_success_response(message="Plan deleted.", data={})


# ---- A business's subscription ----

async def _subscription(db: AsyncSession, business: Business) -> dict:
    state = await SubscriptionService(db).state(business)
    purchases = await CreditPurchaseService(db).recent(business.id, limit=20)
    return build_success_response(
        message="Subscription retrieved.",
        data=AdminSubscription(
            subscription=SubscriptionRead(**state.__dict__),
            business=BusinessRead.model_validate(business),
            purchases=[PurchaseRead.model_validate(p) for p in purchases],
        ),
    )


@router.get("/businesses/{business_id}/subscription", response_model=SuccessResponse[AdminSubscription])
async def get_subscription(business_id: uuid.UUID, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    return await _subscription(db, await BusinessService(db).get(business_id))


@router.post("/businesses/{business_id}/subscription", response_model=SuccessResponse[AdminSubscription])
async def assign_subscription(
    business_id: uuid.UUID, payload: SubscriptionAssign, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)
) -> dict:
    """Starts or renews a plan without online payment (paid in cash, offered, trial…)."""
    service = SubscriptionService(db)
    business = await BusinessService(db).get(business_id)
    plan = await service.get_plan(payload.plan_id)
    note = f"{plan.name} - {payload.note}" if payload.note else f"{plan.name} - assigned by the admin"
    if payload.amount_received:
        # Saved by activate(), in the same transaction as the period it pays for.
        CreditPurchaseService(db).add_manual(business, plan, payload.periods, payload.amount_received, account_id=admin.id)
    await service.activate(business, plan, payload.periods, account_id=admin.id, note=note)
    return await _subscription(db, business)


@router.post("/businesses/{business_id}/subscription/extend", response_model=SuccessResponse[AdminSubscription])
async def extend_subscription(
    business_id: uuid.UUID, payload: SubscriptionExtend, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)
) -> dict:
    business = await BusinessService(db).get(business_id)
    await SubscriptionService(db).extend(business, payload.days, account_id=admin.id)
    return await _subscription(db, business)


@router.post("/businesses/{business_id}/subscription/cancel", response_model=SuccessResponse[AdminSubscription])
async def cancel_subscription(business_id: uuid.UUID, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    business = await BusinessService(db).get(business_id)
    await SubscriptionService(db).cancel(business, account_id=admin.id)
    return await _subscription(db, business)


# ---- Payments received ----

@router.get("/payments", response_model=SuccessResponse[List[AdminPaymentRow]])
async def list_payments(
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=16),
    limit: int = Query(default=50, ge=1, le=200),
    admin: Account = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    query = (
        select(CreditPurchase, Business.name)
        .join(Business, Business.id == CreditPurchase.business_id)
        .where(or_(CreditPurchase.token.is_not(None), CreditPurchase.provider == "manual"))
        .order_by(CreditPurchase.created_at.desc())
        .limit(limit)
    )
    if status_filter:
        query = query.where(CreditPurchase.status == status_filter)
    rows = (await db.execute(query)).all()
    items = [
        AdminPaymentRow(**PurchaseRead.model_validate(p).model_dump(), business_id=p.business_id, business_name=name) for p, name in rows
    ]
    return build_success_response(message="Payments retrieved.", data=items)


@router.post("/payments/{purchase_id}/void", response_model=SuccessResponse[dict])
async def void_manual_payment(purchase_id: uuid.UUID, admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    """Removes from the revenue a payment the admin recorded by mistake. The subscription itself is not changed."""
    await CreditPurchaseService(db).void_manual(purchase_id)
    return build_success_response(message="Payment voided.", data={})


@router.get("/revenue", response_model=SuccessResponse[RevenueSnapshot])
async def revenue_snapshot(admin: Account = Depends(require_super_admin), db: AsyncSession = Depends(get_db)) -> dict:
    data = await RevenueService(db).snapshot()
    return build_success_response(message="Revenue retrieved.", data=RevenueSnapshot.model_validate(data))
