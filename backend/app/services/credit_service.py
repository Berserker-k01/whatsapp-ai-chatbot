"""
Credit ledger operations.

Balances only change through this service, and every change writes a
CreditTransaction row. Consumption is a single conditional UPDATE, so
two concurrent AI replies can never take the balance below zero.
"""

import uuid
from typing import List, Optional, Tuple

from sqlalchemy import func, select, update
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

    async def adjust(self, business_id: uuid.UUID, amount: int, reason: str, note: Optional[str] = None, account_id: Optional[uuid.UUID] = None) -> int:
        """Adds (or, if negative, removes) credits. Refuses to go below zero. Returns the new balance."""
        if amount == 0:
            raise BadRequestException(message="Amount must not be zero.")
        result = await self.session.execute(
            update(Business)
            .where(Business.id == business_id, Business.credits_balance + amount >= 0)
            .values(credits_balance=Business.credits_balance + amount)
            .returning(Business.credits_balance)
        )
        new_balance = result.scalar_one_or_none()
        if new_balance is None:
            if await self.session.get(Business, business_id) is None:
                raise NotFoundException(message="Business not found.")
            raise BadRequestException(message="Not enough credits for this adjustment.")
        await self._record(business_id, amount, new_balance, reason, note, account_id)
        await self.session.commit()
        return new_balance

    async def try_consume(self, business_id: uuid.UUID, amount: int, reason: str, note: Optional[str] = None) -> bool:
        """Takes `amount` credits if the balance allows it. Returns False (and changes nothing) otherwise."""
        if amount <= 0:
            return True
        result = await self.session.execute(
            update(Business)
            .where(Business.id == business_id, Business.credits_balance >= amount)
            .values(credits_balance=Business.credits_balance - amount)
            .returning(Business.credits_balance)
        )
        new_balance = result.scalar_one_or_none()
        if new_balance is None:
            return False
        await self._record(business_id, -amount, new_balance, reason, note, None)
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
