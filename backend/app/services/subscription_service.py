"""
Subscriptions: plans (managed by the super admin) and each business's current period.

Rules (decided with the product owner):
- A period gives the plan's credits; at its end they expire and the AI pauses until renewal.
- Renewal is manual (Tchin has no recurring payments): the business pays one period at a time.
  Renewing the same plan before the end adds one period after the current end, and its credits now.
  Taking another plan starts a new period today; the old plan's remaining credits are dropped.
- Extra credits (welcome, packs, offered) never expire and are used after the plan's credits.
  Packs can only be bought while subscribed.
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import CreditReason
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.db.session import AsyncSessionLocal
from app.models.business import Business
from app.models.credit_purchase import CreditPurchase
from app.models.plan import Plan
from app.services.credit_service import CreditService

logger = logging.getLogger("app.subscriptions")

# Renewal reminders start this many days before the end.
RENEW_SOON_DAYS = 5


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    # SQLite returns naive datetimes; every stored date is UTC.
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@dataclass
class SubscriptionState:
    status: str  # none (never subscribed), active, expired
    plan_id: Optional[uuid.UUID]
    plan_name: Optional[str]
    plan_credits: int
    plan_quota: Optional[int]
    extra_credits: int
    total_credits: int
    started_at: Optional[datetime]
    ends_at: Optional[datetime]
    days_left: Optional[int]
    renew_soon: bool
    ai_paused: bool


def subscription_state(business: Business, plan: Optional[Plan]) -> SubscriptionState:
    ends_at = _aware(business.subscription_ends_at)
    now = utcnow()
    if ends_at is None:
        status = "none"
    elif ends_at > now:
        status = "active"
    else:
        status = "expired"
    days_left = max(0, (ends_at - now).days) if status == "active" and ends_at else None
    return SubscriptionState(
        status=status,
        plan_id=business.plan_id,
        plan_name=plan.name if plan else (business.plan if business.plan_id else None),
        plan_credits=business.plan_credits if status == "active" else 0,
        plan_quota=plan.credits if plan else None,
        extra_credits=business.credits_balance,
        total_credits=(business.plan_credits if status == "active" else 0) + business.credits_balance,
        started_at=_aware(business.subscription_started_at),
        ends_at=ends_at,
        days_left=days_left,
        renew_soon=status == "active" and ends_at is not None and ends_at - now <= timedelta(days=RENEW_SOON_DAYS),
        # Never subscribed: the welcome credits work. Expired: paused, whatever the extra credits.
        ai_paused=status == "expired" or (status == "none" and business.credits_balance <= 0),
    )


class SubscriptionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.credits = CreditService(session)

    # ---- Plans ----

    async def list_plans(self, active_only: bool = False) -> List[Plan]:
        query = select(Plan).order_by(Plan.sort_order, Plan.price, Plan.name)
        if active_only:
            query = query.where(Plan.is_active.is_(True))
        return list((await self.session.execute(query)).scalars().all())

    async def get_plan(self, plan_id: uuid.UUID) -> Plan:
        plan = await self.session.get(Plan, plan_id)
        if plan is None:
            raise NotFoundException(message="Plan not found.")
        return plan

    async def create_plan(self, **fields) -> Plan:
        plan = Plan(**fields)
        self.session.add(plan)
        await self.session.commit()
        await self.session.refresh(plan)
        return plan

    async def update_plan(self, plan: Plan, **fields) -> Plan:
        for key, value in fields.items():
            setattr(plan, key, value)
        await self.session.commit()
        await self.session.refresh(plan)
        return plan

    async def delete_plan(self, plan: Plan) -> None:
        """Deletes a plan nobody ever used; a used plan must be deactivated instead (history stays readable)."""
        used = await self.session.execute(select(func.count(Business.id)).where(Business.plan_id == plan.id))
        bought = await self.session.execute(select(func.count(CreditPurchase.id)).where(CreditPurchase.plan_id == plan.id))
        if used.scalar_one() or bought.scalar_one():
            raise ConflictException(message="This plan is or was used: deactivate it instead.")
        await self.session.delete(plan)
        await self.session.commit()

    async def plan_of(self, business: Business) -> Optional[Plan]:
        return await self.session.get(Plan, business.plan_id) if business.plan_id else None

    async def state(self, business: Business) -> SubscriptionState:
        return subscription_state(business, await self.plan_of(business))

    # ---- Periods ----

    async def activate(
        self, business: Business, plan: Plan, periods: int = 1, account_id: Optional[uuid.UUID] = None, note: Optional[str] = None
    ) -> Business:
        """Starts or renews `periods` periods of `plan` and grants its credits. Commits."""
        if periods < 1:
            raise BadRequestException(message="At least one period.")
        now = utcnow()
        ends_at = _aware(business.subscription_ends_at)
        active = ends_at is not None and ends_at > now
        length = timedelta(days=plan.period_days * periods)
        granted = plan.credits * periods
        if active and business.plan_id == plan.id:
            new_end = ends_at + length
            new_plan_credits = business.plan_credits + granted
        else:
            business.subscription_started_at = now
            new_end = now + length
            new_plan_credits = granted
        business.plan_id = plan.id
        business.plan = plan.name[:30]
        business.subscription_ends_at = new_end
        await self.session.flush()
        label = note or f"{plan.name} until {new_end.date().isoformat()}"
        await self.credits.set_plan_credits(business.id, new_plan_credits, CreditReason.SUBSCRIPTION.value, note=label[:255], account_id=account_id)
        await self.session.commit()
        await self.session.refresh(business)
        logger.info("Business %s subscribed to %s until %s.", business.id, plan.name, new_end.isoformat())
        return business

    async def extend(self, business: Business, days: int, account_id: Optional[uuid.UUID] = None) -> Business:
        """Moves the end of the current period (admin gesture). Credits are not changed."""
        if business.plan_id is None or business.subscription_ends_at is None:
            raise BadRequestException(message="This business has no subscription to extend.")
        base = max(_aware(business.subscription_ends_at), utcnow())
        business.subscription_ends_at = base + timedelta(days=days)
        await self.session.commit()
        await self.session.refresh(business)
        return business

    async def cancel(self, business: Business, account_id: Optional[uuid.UUID] = None) -> Business:
        """Ends the period now: the plan's credits expire and the AI pauses."""
        if business.subscription_ends_at is None:
            raise BadRequestException(message="This business has no subscription.")
        business.subscription_ends_at = utcnow()
        await self.session.flush()
        await self.credits.set_plan_credits(business.id, 0, CreditReason.PLAN_EXPIRED.value, note="Subscription cancelled", account_id=account_id)
        await self.session.commit()
        await self.session.refresh(business)
        return business

    async def expire_due(self) -> int:
        """Removes the plan credits of every period that has ended. Returns how many businesses."""
        rows = await self.session.execute(
            select(Business.id).where(Business.subscription_ends_at <= utcnow(), Business.plan_credits > 0)
        )
        ids = [r for (r,) in rows.all()]
        for business_id in ids:
            business = await self.session.get(Business, business_id)
            if business is None:
                continue
            await self.session.refresh(business)
            # A renewal may have happened since the query.
            if _aware(business.subscription_ends_at) > utcnow():
                continue
            await self.credits.set_plan_credits(business_id, 0, CreditReason.PLAN_EXPIRED.value, note="End of the subscription period")
            await self.session.commit()
            logger.info("Subscription of business %s ended: plan credits expired.", business_id)
        return len(ids)


class SubscriptionRunner:
    """Background loop that expires ended periods (the AI is already paused by the credit gate)."""

    INTERVAL_SECONDS = 300
    _task: Optional[asyncio.Task] = None

    @classmethod
    def start(cls) -> None:
        if cls._task is None or cls._task.done():
            cls._task = asyncio.create_task(cls._loop())

    @classmethod
    async def stop(cls) -> None:
        if cls._task is not None:
            cls._task.cancel()
            try:
                await cls._task
            except (asyncio.CancelledError, Exception):
                pass
            cls._task = None

    @classmethod
    async def _loop(cls) -> None:
        while True:
            try:
                async with AsyncSessionLocal() as session:
                    await SubscriptionService(session).expire_due()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Expiring ended subscriptions failed; will retry.")
            await asyncio.sleep(cls.INTERVAL_SECONDS)
