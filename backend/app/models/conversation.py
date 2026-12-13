"""
Conversation model.

Represents one conversation thread belonging to a user. A user can
have multiple conversations over time (e.g. separate topics or
separate WhatsApp sessions) -- this is what makes "load conversation
history" meaningful rather than just one giant message log per user.
"""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.guid_type import GUID


class Conversation(Base):
    """A single conversation thread between a user and the bot."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Who answers: the AI, a human agent (after a handoff), or nobody (closed).
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="ai")  # ai | human | closed
    assigned_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("ai_agents.id", ondelete="SET NULL"), nullable=True)
    handoff_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Long-term memory: a rolling summary of messages older than the context window.
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    summarized_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="conversations")

    # One conversation can have many messages. Deleting a conversation
    # cascades to delete all of its messages -- no orphaned rows.
    messages: Mapped[List["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )

    def __repr__(self) -> str:
        return f"<Conversation id={self.id} user_id={self.user_id}>"
