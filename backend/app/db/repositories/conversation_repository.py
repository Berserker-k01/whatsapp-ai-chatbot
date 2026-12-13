"""Conversation repository: raw queries, scoped to a business where it matters."""

import uuid
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, business_id: uuid.UUID, user_id: uuid.UUID, title: Optional[str] = None) -> Conversation:
        conversation = Conversation(business_id=business_id, user_id=user_id, title=title)
        self.session.add(conversation)
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation

    async def get_by_id(self, conversation_id: uuid.UUID, with_messages: bool = False) -> Optional[Conversation]:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        if with_messages:
            stmt = stmt.options(selectinload(Conversation.messages))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: uuid.UUID) -> List[Conversation]:
        stmt = select(Conversation).where(Conversation.user_id == user_id).order_by(Conversation.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all(self, business_id: uuid.UUID, limit: int = 50, offset: int = 0) -> List[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.business_id == business_id)
            .options(selectinload(Conversation.user))
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_all(self, business_id: uuid.UUID) -> int:
        result = await self.session.execute(select(func.count(Conversation.id)).where(Conversation.business_id == business_id))
        return result.scalar_one()

    async def delete(self, conversation: Conversation) -> None:
        await self.session.delete(conversation)
        await self.session.flush()
