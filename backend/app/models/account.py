"""
Account model: a person who signs in to the Wasell dashboard.

Not to be confused with User, which is a WhatsApp end customer of a
business. A super_admin account has no business and sees the whole
platform; every other role belongs to exactly one business.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import AccountRole
from app.db.base import Base
from app.db.guid_type import GUID


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=AccountRole.AGENT.value)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    business: Mapped[Optional["Business"]] = relationship(back_populates="accounts")

    @property
    def is_super_admin(self) -> bool:
        return self.role == AccountRole.SUPER_ADMIN.value

    def __repr__(self) -> str:
        return f"<Account id={self.id} email={self.email!r} role={self.role}>"
