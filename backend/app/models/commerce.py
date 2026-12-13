"""
Commerce models: categories, tax rates, parties (customers/suppliers),
items (products/services with stock), invoices (sales and purchase
bills share one table, told apart by `kind`), invoice lines, payments.

Amounts are Numeric(18, 4): enough for every ISO currency (0 to 3
decimals) and for unit prices with sub-cent precision. Invoice lines
keep a snapshot of the item's name, price, tax rate and cost, so
editing an item never rewrites past invoices.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.guid_type import GUID

Money = Numeric(18, 4)


def _business_fk() -> Mapped[uuid.UUID]:
    return mapped_column(GUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = _business_fk()
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TaxRate(Base):
    __tablename__ = "tax_rates"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = _business_fk()
    name: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g. "TVA 18%", "GST 5%"
    rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)  # percent
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Party(Base):
    """A customer and/or supplier the business invoices or buys from."""

    __tablename__ = "parties"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = _business_fk()
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="customer")  # customer | supplier | both
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tax_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Item(Base):
    __tablename__ = "items"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = _business_fk()
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    tax_rate_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("tax_rates.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="product")  # product | service
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    sku: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="pcs")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sale_price: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    purchase_price: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    stock_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3), nullable=False, default=0)
    low_stock_threshold: Mapped[Decimal] = mapped_column(Numeric(18, 3), nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Invoice(Base):
    """A sale invoice (kind=sale) or a purchase bill (kind=purchase)."""

    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("business_id", "kind", "number", name="uq_invoices_business_kind_number"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = _business_fk()
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # sale | purchase
    number: Mapped[str] = mapped_column(String(30), nullable=False)
    party_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("parties.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="draft")  # draft | issued | partial | paid | cancelled
    issue_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    tax_total: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    total: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    amount_paid: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lines: Mapped[List["InvoiceLine"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", order_by="InvoiceLine.position"
    )
    payments: Mapped[List["Payment"]] = relationship(back_populates="invoice", cascade="all, delete-orphan", order_by="Payment.paid_on")
    party: Mapped[Optional["Party"]] = relationship()


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("items.id", ondelete="SET NULL"), nullable=True, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Money, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=0)
    unit_cost: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0)  # for profit in sales reports
    line_subtotal: Mapped[Decimal] = mapped_column(Money, nullable=False)
    line_tax: Mapped[Decimal] = mapped_column(Money, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Money, nullable=False)

    invoice: Mapped["Invoice"] = relationship(back_populates="lines")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    method: Mapped[str] = mapped_column(String(30), nullable=False, default="cash")
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    invoice: Mapped["Invoice"] = relationship(back_populates="payments")
