"""
User repository: raw queries for WhatsApp end customers.

Every query is scoped to one business.
"""

import uuid
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, business_id: uuid.UUID, phone_number: str, name: Optional[str] = None) -> User:
        user = User(business_id=business_id, phone_number=phone_number, name=name)
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def get_by_id(self, business_id: uuid.UUID, user_id: uuid.UUID) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.id == user_id, User.business_id == business_id))
        return result.scalar_one_or_none()

    async def get_by_phone_number(self, business_id: uuid.UUID, phone_number: str) -> Optional[User]:
        result = await self.session.execute(
            select(User).where(User.business_id == business_id, User.phone_number == phone_number)
        )
        return result.scalar_one_or_none()

    async def get_all(self, business_id: uuid.UUID, limit: int = 50, offset: int = 0) -> List[User]:
        stmt = select(User).where(User.business_id == business_id).order_by(User.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_all(self, business_id: uuid.UUID) -> int:
        result = await self.session.execute(select(func.count(User.id)).where(User.business_id == business_id))
        return result.scalar_one()
