"""
Business model (the SaaS tenant).

Every customer, conversation, message and setting belongs to exactly
one business. A business has its own WhatsApp number, display
currency/language, credit balance and team of accounts.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import BusinessStatus
from app.db.base import Base
from app.db.guid_type import GUID


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    language: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=BusinessStatus.ACTIVE.value)
    plan: Mapped[str] = mapped_column(String(30), nullable=False, default="free")
    # Credits that never expire: welcome credits, packs bought, credits offered by the admin.
    credits_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Subscription: the plan's credits for the current period (used first, gone when it ends).
    plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    plan_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    subscription_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # None: never subscribed (welcome credits still usable). In the past: expired, the AI is paused.
    subscription_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # WhatsApp Cloud API connection. phone_number_id routes incoming webhooks to this business.
    whatsapp_phone_number_id: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    whatsapp_business_account_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    whatsapp_access_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Filled by Embedded Signup from Meta: the number customers see, and the name Meta verified.
    whatsapp_display_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    whatsapp_verified_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    # Two-step verification PIN Wasell set when registering the number (needed to register it again). Never returned.
    whatsapp_pin: Mapped[Optional[str]] = mapped_column(String(6), nullable=True)
    # Short code customers send to the shared Wasell number to reach this business ("#CODE").
    wa_code: Mapped[Optional[str]] = mapped_column(String(20), unique=True, index=True, nullable=True)

    # QR code connection through Evolution API (unofficial). evo_token authenticates its webhook; never returned.
    evo_instance: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    evo_token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    evo_state: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    evo_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # First time the phone was linked: the warm-up period counts from here.
    evo_connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # When a manager accepted the risks of the unofficial connection.
    evo_risk_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    accounts: Mapped[List["Account"]] = relationship(back_populates="business")

    @property
    def is_active(self) -> bool:
        return self.status == BusinessStatus.ACTIVE.value

    @property
    def subscription_status(self) -> str:
        """none (never subscribed), active, or expired (the AI is paused until renewal)."""
        ends_at = self.subscription_ends_at
        if ends_at is None:
            return "none"
        if ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=timezone.utc)
        return "active" if ends_at > datetime.now(timezone.utc) else "expired"

    @property
    def total_credits(self) -> int:
        """Credits usable now: the plan's (only while the period runs) plus the extra credits."""
        return (self.plan_credits if self.subscription_status == "active" else 0) + self.credits_balance

    @property
    def ai_paused(self) -> bool:
        status = self.subscription_status
        return status == "expired" or (status == "none" and self.credits_balance <= 0)

    @property
    def whatsapp_mode(self) -> str:
        """dedicated: its own number through Meta. qr: its own number linked by QR code. shared: the Wasell number."""
        if self.whatsapp_phone_number_id:
            return "dedicated"
        return "qr" if self.evo_instance else "shared"

    @property
    def shared_link(self) -> Optional[str]:
        """wa.me link that opens a chat with the shared number, prefilled with this business's code."""
        from app.services.shared_number_service import shared_link

        return shared_link(self)

    @property
    def campaigns_enabled(self) -> bool:
        from app.config.settings import get_settings

        # Never on a QR-linked number: bulk sending is what gets those numbers banned.
        mode = self.whatsapp_mode
        return mode == "dedicated" or (mode == "shared" and get_settings().shared_number_campaigns)

    def __repr__(self) -> str:
        return f"<Business id={self.id} name={self.name!r}>"
