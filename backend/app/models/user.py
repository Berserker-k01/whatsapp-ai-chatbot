"""
User model.

Represents a person interacting with the bot. `phone_number` is the
natural unique identifier for a WhatsApp user -- storing it now
means Phase 3 (WhatsApp Cloud API integration) can look up/create
a User purely by phone number, with no schema change needed.
"""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.guid_type import GUID


class User(Base):
    """A single end user of the WhatsApp AI bot."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("business_id", "phone_number", name="uq_users_business_phone"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone_number: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Comma-separated tags used to target campaigns, e.g. "vip,lagos".
    tags: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # One user can have many conversations. Deleting a user cascades
    # to their conversations (and, transitively, their messages).
    conversations: Mapped[List["Conversation"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} phone_number={self.phone_number}>"
