"""
Conversation repository.

All raw SQLAlchemy queries for the Conversation model.
"""

import uuid
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation


class ConversationRepository:
    """Data-access layer for the Conversation model."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, user_id: uuid.UUID, title: Optional[str] = None) -> Conversation:
        """Inserts a new conversation row for the given user."""
        conversation = Conversation(user_id=user_id, title=title)
        self.session.add(conversation)
        await self.session.flush()
        await self.session.refresh(conversation)
        return conversation

    async def get_by_id(self, conversation_id: uuid.UUID, with_messages: bool = False) -> Optional[Conversation]:
        """
        Fetches a conversation by id.

        with_messages=True eagerly loads its messages in the same
        query (avoiding a lazy-load error on an async session), for
        callers that need the full thread in one round trip.
        """
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        if with_messages:
            stmt = stmt.options(selectinload(Conversation.messages))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: uuid.UUID) -> List[Conversation]:
        """Fetches all conversations belonging to a given user, newest first."""
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all(self, limit: int = 50, offset: int = 0) -> List[Conversation]:
        """Lists conversations across all users, newest first -- used by the admin dashboard."""
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.user))
            .order_by(Conversation.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_all(self) -> int:
        result = await self.session.execute(select(func.count(Conversation.id)))
        return result.scalar_one()

    async def delete(self, conversation: Conversation) -> None:
        """Deletes a conversation. Cascade rules handle its messages."""
        await self.session.delete(conversation)
        await self.session.flush()
