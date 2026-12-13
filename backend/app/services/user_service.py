"""
User service: WhatsApp end customers of one business.

A phone number is unique within a business; the same person can be a
customer of several businesses.
"""

import uuid
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictException, NotFoundException
from app.db.repositories.user_repository import UserRepository
from app.models.conversation import Conversation
from app.models.user import User


def tag_filter(tag: str):
    """Matches one tag inside the comma-separated `tags` column."""
    tag = tag.strip().lower()
    padded = "," + func.coalesce(User.tags, "") + ","
    return padded.like(f"%,{tag},%")


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = UserRepository(session)

    async def create_user(self, business_id: uuid.UUID, phone_number: str, name: Optional[str] = None, **extra) -> User:
        if await self.repository.get_by_phone_number(business_id, phone_number) is not None:
            raise ConflictException(message="A customer with this phone number already exists.", details={"phone_number": phone_number})
        user = await self.repository.create(business_id=business_id, phone_number=phone_number, name=name)
        for key, value in extra.items():
            setattr(user, key, value.strip() or None if isinstance(value, str) else value)
        await self.session.commit()
        await self.session.refresh(user)  # updated_at is set by the database
        return user

    async def update_user(self, business_id: uuid.UUID, user_id: uuid.UUID, fields: dict) -> User:
        user = await self.get_user(business_id, user_id)
        for key, value in fields.items():
            setattr(user, key, value.strip() or None if isinstance(value, str) else value)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def delete_user(self, business_id: uuid.UUID, user_id: uuid.UUID) -> None:
        await self.get_user(business_id, user_id)
        # Load the cascade (conversations -> messages) up front: async sessions cannot lazy-load during delete.
        user = (
            await self.session.execute(
                select(User)
                .where(User.id == user_id)
                .options(selectinload(User.conversations).selectinload(Conversation.messages))
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        await self.session.delete(user)
        await self.session.commit()

    async def search(
        self,
        business_id: uuid.UUID,
        search: Optional[str] = None,
        tag: Optional[str] = None,
        opted_in: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        """Contacts with their conversation count and last activity, newest activity first."""
        stats = (
            select(
                Conversation.user_id,
                func.count(Conversation.id).label("n"),
                func.max(Conversation.last_message_at).label("last"),
            )
            .where(Conversation.business_id == business_id)
            .group_by(Conversation.user_id)
            .subquery()
        )
        query = select(User, stats.c.n, stats.c.last).outerjoin(stats, stats.c.user_id == User.id).where(User.business_id == business_id)
        if search:
            like = f"%{search.strip()}%"
            query = query.where(or_(User.name.ilike(like), User.phone_number.ilike(like), User.email.ilike(like)))
        if tag:
            query = query.where(tag_filter(tag))
        if opted_in is not None:
            query = query.where(User.marketing_opt_in.is_(opted_in))
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = await self.session.execute(
            query.order_by(func.coalesce(stats.c.last, User.created_at).desc()).limit(limit).offset(offset)
        )
        items = []
        for user, count, last in rows.all():
            data = {c.key: getattr(user, c.key) for c in User.__table__.columns}
            data.update(conversation_count=int(count or 0), last_message_at=last)
            items.append(data)
        return items, int(total or 0)

    async def all_tags(self, business_id: uuid.UUID) -> list[dict]:
        rows = await self.session.scalars(select(User.tags).where(User.business_id == business_id, User.tags.is_not(None)))
        counts: dict[str, int] = {}
        for tags in rows:
            for tag in (tags or "").split(","):
                if tag:
                    counts[tag] = counts.get(tag, 0) + 1
        return [{"tag": t, "count": n} for t, n in sorted(counts.items())]

    async def get_user(self, business_id: uuid.UUID, user_id: uuid.UUID) -> User:
        user = await self.repository.get_by_id(business_id, user_id)
        if user is None:
            raise NotFoundException(message="User not found.", details={"user_id": str(user_id)})
        return user

    async def get_or_create_by_phone(self, business_id: uuid.UUID, phone_number: str, name: Optional[str] = None) -> User:
        """Used by the WhatsApp webhook: a first message from a new number creates the customer."""
        existing = await self.repository.get_by_phone_number(business_id, phone_number)
        if existing is not None:
            # Fill in the WhatsApp profile name the first time we learn it.
            if name and not existing.name:
                existing.name = name
                await self.session.commit()
            return existing
        user = await self.repository.create(business_id=business_id, phone_number=phone_number, name=name)
        await self.session.commit()
        return user

    async def list_users(self, business_id: uuid.UUID, limit: int = 50, offset: int = 0) -> tuple[List[User], int]:
        users = await self.repository.get_all(business_id, limit=limit, offset=offset)
        total = await self.repository.count_all(business_id)
        return users, total
