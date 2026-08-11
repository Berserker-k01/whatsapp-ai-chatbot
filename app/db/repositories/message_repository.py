"""
Message repository.

All raw SQLAlchemy queries for the Message model. This is the
lowest-level piece of the memory system -- MemoryService builds on
top of these two methods to provide "save a turn" / "load history".
"""

import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MessageRole
from app.models.message import Message


class MessageRepository:
    """Data-access layer for the Message model."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, conversation_id: uuid.UUID, role: MessageRole, content: str) -> Message:
        """Inserts a new message row into a conversation."""
        message = Message(conversation_id=conversation_id, role=role, content=content)
        self.session.add(message)
        await self.session.flush()
        await self.session.refresh(message)
        return message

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
