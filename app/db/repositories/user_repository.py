"""
User repository.

All raw SQLAlchemy queries for the User model live here. Services
call these methods instead of writing queries themselves -- this is
what lets us swap query implementations (e.g. add caching later)
without touching business logic in app/services/.
"""

import uuid
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """Data-access layer for the User model."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, phone_number: str, name: Optional[str] = None) -> User:
        """Inserts a new user row and flushes so its generated id is available."""
        user = User(phone_number=phone_number, name=name)
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        """Fetches a user by primary key, or None if it doesn't exist."""
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_phone_number(self, phone_number: str) -> Optional[User]:
        """Fetches a user by their unique phone number, or None if not found."""
        result = await self.session.execute(select(User).where(User.phone_number == phone_number))
        return result.scalar_one_or_none()

    async def get_all(self, limit: int = 50, offset: int = 0) -> List[User]:
        """Lists users, newest first, paginated -- used by the admin dashboard's user list."""
        stmt = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_all(self) -> int:
        result = await self.session.execute(select(func.count(User.id)))
        return result.scalar_one()
