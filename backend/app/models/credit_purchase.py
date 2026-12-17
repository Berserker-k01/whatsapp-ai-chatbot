"""
Payments for credits. One row per checkout started with Tchin, or per payment the admin recorded
(provider "manual": cash, transfer). For Tchin, the credits are granted once,
when the payment is confirmed (signed webhook or status check), never from the browser alone.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.guid_type import GUID


class CreditPurchase(Base):
    __tablename__ = "credit_purchases"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(20), nullable=False, default="tchin")
    # "pack" (credits that never expire) or "subscription" (one period of a plan).
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="pack", server_default="pack")
    plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    # Tchin's payment token: the reference its webhooks carry.
    token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, unique=True, index=True)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    # Price of the pack, in F CFA (XOF), as sent to Tchin.
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="XOF")
    env: Mapped[str] = mapped_column(String(8), nullable=False)
    # pending, completed, failed, cancelled
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    method: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    paid_amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fee: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    net: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fail_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
