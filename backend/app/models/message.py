"""
Message model.

This is the heart of the memory system: every user message and
every assistant reply is stored as one row here, tagged with a
role. Ordering by created_at within a conversation reconstructs the
full chat history -- exactly the shape a future LLM call will need
for context (a list of {role, content} turns).
"""

import uuid
from datetime import datetime, timezone

from typing import Optional

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import MessageRole
from app.db.base import Base
from app.db.guid_type import GUID


class Message(Base):
    """A single message (user, assistant, or system) within a conversation."""

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[MessageRole] = mapped_column(Enum(MessageRole, name="message_role"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # WhatsApp's own message id (wamid) for incoming messages; used to drop duplicate webhook deliveries.
    external_id: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    # Set when a team member typed this reply in the inbox (instead of the AI).
    author_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )

    # Python-side default keeps microseconds, so a reply stored in the same second as the
    # customer's message still sorts after it.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), index=True
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")

    def __repr__(self) -> str:
        return f"<Message id={self.id} role={self.role.value} conversation_id={self.conversation_id}>"
