"""
Credit ledger operations.

Balances only change through this service, and every change writes a
CreditTransaction row (its balance_after is the total: plan + extra credits).

Two balances per business:
- plan_credits: the subscription's credits for the current period. Used first; gone when it ends.
- credits_balance: extra credits that never expire (welcome, packs bought, offered by the admin).

Consumption is a single conditional UPDATE, so two concurrent AI replies can never take a balance
below zero, and it refuses when the subscription has ended (the AI is paused until renewal).
A business that never subscribed may still use its extra credits (the welcome credits).
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.business import Business
from app.models.credit_transaction import CreditTransaction


class CreditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _record(self, business_id: uuid.UUID, amount: int, balance_after: int, reason: str, note: Optional[str], account_id: Optional[uuid.UUID]) -> CreditTransaction:
        tx = CreditTransaction(
            business_id=business_id, amount=amount, balance_after=balance_after, reason=reason, note=note, account_id=account_id
        )
        self.session.add(tx)
        await self.session.flush()
        return tx

    async def adjust(
        self, business_id: uuid.UUID, amount: int, reason: str, note: Optional[str] = None, account_id: Optional[uuid.UUID] = None, commit: bool = True
    ) -> int:
        """Adds (or, if negative, removes) extra credits. Refuses to go below zero. Returns the new total."""
        if amount == 0:
            raise BadRequestException(message="Amount must not be zero.")
        result = await self.session.execute(
            update(Business)
            .where(Business.id == business_id, Business.credits_balance + amount >= 0)
            .values(credits_balance=Business.credits_balance + amount)
            .returning(Business.credits_balance + Business.plan_credits)
        )
        total = result.scalar_one_or_none()
        if total is None:
            if await self.session.get(Business, business_id) is None:
                raise NotFoundException(message="Business not found.")
            raise BadRequestException(message="Not enough credits for this adjustment.")
        await self._record(business_id, amount, total, reason, note, account_id)
        if commit:
            await self.session.commit()
        return total

    async def set_plan_credits(
        self, business_id: uuid.UUID, plan_credits: int, reason: str, note: Optional[str] = None, account_id: Optional[uuid.UUID] = None
    ) -> int:
        """Sets the plan's credits for the period (new period, or 0 when it ends). Does not commit."""
        row = await self.session.execute(select(Business.plan_credits, Business.credits_balance).where(Business.id == business_id))
        current = row.one_or_none()
        if current is None:
            raise NotFoundException(message="Business not found.")
        await self.session.execute(update(Business).where(Business.id == business_id).values(plan_credits=plan_credits))
        delta = plan_credits - current.plan_credits
        if delta:
            await self._record(business_id, delta, plan_credits + current.credits_balance, reason, note, account_id)
        return plan_credits + current.credits_balance

    async def try_consume(self, business_id: uuid.UUID, amount: int, reason: str, note: Optional[str] = None) -> bool:
        """
        Takes `amount` credits, plan credits first, if the subscription allows it and the balances
        cover it. Returns False (and changes nothing) otherwise.
        """
        if amount <= 0:
            return True
        from_plan = Business.plan_credits >= amount
        result = await self.session.execute(
            update(Business)
            .where(
                Business.id == business_id,
                Business.plan_credits + Business.credits_balance >= amount,
                or_(Business.subscription_ends_at.is_(None), Business.subscription_ends_at > datetime.now(timezone.utc)),
            )
            # Both expressions read the row as it was before this UPDATE.
            .values(
                plan_credits=case((from_plan, Business.plan_credits - amount), else_=0),
                credits_balance=case((from_plan, Business.credits_balance), else_=Business.credits_balance - (amount - Business.plan_credits)),
            )
            .returning(Business.plan_credits + Business.credits_balance)
        )
        total = result.scalar_one_or_none()
        if total is None:
            return False
        await self._record(business_id, -amount, total, reason, note, None)
        await self.session.commit()
        return True

    async def refund(self, business_id: uuid.UUID, amount: int, reason: str, note: Optional[str] = None) -> None:
        """Gives back credits taken by try_consume when the paid action then failed."""
        if amount > 0:
            await self.adjust(business_id, amount, reason, note=note)

    async def list_transactions(self, business_id: uuid.UUID, limit: int = 50, offset: int = 0) -> Tuple[List[CreditTransaction], int]:
        rows = await self.session.execute(
            select(CreditTransaction)
            .where(CreditTransaction.business_id == business_id)
            .order_by(CreditTransaction.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        total = await self.session.execute(select(func.count(CreditTransaction.id)).where(CreditTransaction.business_id == business_id))
        return list(rows.scalars().all()), total.scalar_one()
