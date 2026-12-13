"""
Message repository.

All raw SQLAlchemy queries for the Message model. This is the
lowest-level piece of the memory system -- MemoryService builds on
top of these two methods to provide "save a turn" / "load history".
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MessageRole
from app.models.conversation import Conversation
from app.models.message import Message


class MessageRepository:
    """Data-access layer for the Message model."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        conversation_id: uuid.UUID,
        role: MessageRole,
        content: str,
        external_id: Optional[str] = None,
        author_account_id: Optional[uuid.UUID] = None,
    ) -> Message:
        """Inserts a new message row and bumps the conversation's activity time (inbox ordering)."""
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            external_id=external_id,
            author_account_id=author_account_id,
        )
        self.session.add(message)
        now = datetime.now(timezone.utc)
        await self.session.execute(
            update(Conversation).where(Conversation.id == conversation_id).values(last_message_at=now, updated_at=now)
        )
        await self.session.flush()
        await self.session.refresh(message)
        return message

    async def count_for_conversation(self, conversation_id: uuid.UUID) -> int:
        result = await self.session.execute(select(func.count(Message.id)).where(Message.conversation_id == conversation_id))
        return int(result.scalar_one())

    async def get_range(self, conversation_id: uuid.UUID, offset: int, limit: int) -> List[Message]:
        """Messages [offset, offset+limit) in chronological order (used to summarize old history)."""
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .offset(offset)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def exists_external_id(self, external_id: str) -> bool:
        result = await self.session.execute(select(Message.id).where(Message.external_id == external_id).limit(1))
        return result.scalar_one_or_none() is not None

    async def get_by_conversation_id(
        self,
        conversation_id: uuid.UUID,
        limit: Optional[int] = None,
    ) -> List[Message]:
        """
        Fetches messages for a conversation in chronological order
        (oldest first) -- the order a memory/context window needs.

        `limit`, when given, returns only the most recent N messages
        (still returned oldest-first) -- useful later for capping how
        much history gets sent to an LLM as context.
        """
        stmt = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc())

        if limit is not None:
            # Fetch the most recent `limit` rows, then re-sort ascending
            # so the caller always receives chronological order.
            stmt = select(Message).where(Message.conversation_id == conversation_id).order_by(
                Message.created_at.desc()
            ).limit(limit)
            result = await self.session.execute(stmt)
            messages = list(result.scalars().all())
            return list(reversed(messages))

        result = await self.session.execute(stmt)
        return list(result.scalars().all())
