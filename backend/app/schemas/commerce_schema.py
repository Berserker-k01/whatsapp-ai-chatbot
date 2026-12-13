"""Request/response bodies for categories, taxes, parties, items, invoices, payments."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

PartyKind = Literal["customer", "supplier", "both"]
ItemKind = Literal["product", "service"]
InvoiceKind = Literal["sale", "purchase"]


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Categories & tax rates ----

class CategoryWrite(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=255)


class CategoryRead(_Read):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    item_count: int = 0


class TaxRateWrite(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    rate: Decimal = Field(ge=0, le=100)
    is_default: bool = False


class TaxRateRead(_Read):
    id: uuid.UUID
    name: str
    rate: float
    is_default: bool


# ---- Parties ----

class PartyWrite(BaseModel):
    kind: PartyKind = "customer"
    name: str = Field(min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = Field(default=None, max_length=1000)
    tax_id: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=2000)
    opening_balance: Decimal = Decimal(0)


class PartyUpdate(BaseModel):
    kind: Optional[PartyKind] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = Field(default=None, max_length=1000)
    tax_id: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=2000)
    opening_balance: Optional[Decimal] = None


class PartyRead(_Read):
    id: uuid.UUID
    kind: str
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    tax_id: Optional[str] = None
    notes: Optional[str] = None
    opening_balance: float
    created_at: datetime
    # Outstanding amounts on issued invoices (+ opening balance): what they owe us / what we owe them.
    receivable: float = 0
    payable: float = 0
    invoice_count: int = 0


# ---- Items ----

class ItemWrite(BaseModel):
    kind: ItemKind = "product"
    name: str = Field(min_length=1, max_length=150)
    sku: Optional[str] = Field(default=None, max_length=60)
    unit: str = Field(default="pcs", min_length=1, max_length=20)
    description: Optional[str] = Field(default=None, max_length=2000)
    category_id: Optional[uuid.UUID] = None
    tax_rate_id: Optional[uuid.UUID] = None
    sale_price: Decimal = Field(default=Decimal(0), ge=0)
    purchase_price: Decimal = Field(default=Decimal(0), ge=0)
    stock_quantity: Decimal = Decimal(0)
    low_stock_threshold: Decimal = Field(default=Decimal(0), ge=0)
    is_active: bool = True


class ItemUpdate(BaseModel):
    kind: Optional[ItemKind] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    sku: Optional[str] = Field(default=None, max_length=60)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=20)
    description: Optional[str] = Field(default=None, max_length=2000)
    category_id: Optional[uuid.UUID] = None
    tax_rate_id: Optional[uuid.UUID] = None
    sale_price: Optional[Decimal] = Field(default=None, ge=0)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0)
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class StockAdjustment(BaseModel):
    delta: Decimal  # positive adds stock, negative removes it
    note: Optional[str] = Field(default=None, max_length=255)


class ItemRead(_Read):
    id: uuid.UUID
    kind: str
    name: str
    sku: Optional[str] = None
    unit: str
    description: Optional[str] = None
    category_id: Optional[uuid.UUID] = None
    tax_rate_id: Optional[uuid.UUID] = None
    sale_price: float
    purchase_price: float
    stock_quantity: float
    low_stock_threshold: float
    is_active: bool
    created_at: datetime
    low_stock: bool = False


# ---- Invoices ----

class InvoiceLineWrite(BaseModel):
    item_id: Optional[uuid.UUID] = None
    description: Optional[str] = Field(default=None, max_length=255)  # defaults to the item's name
    quantity: Decimal = Field(gt=0)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)  # defaults to the item's price
    tax_rate: Optional[Decimal] = Field(default=None, ge=0, le=100)  # defaults to the item's tax rate


class InvoiceWrite(BaseModel):
    kind: InvoiceKind = "sale"
    party_id: Optional[uuid.UUID] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    lines: List[InvoiceLineWrite] = Field(min_length=1, max_length=200)
    issue: bool = False  # create and issue in one step


class InvoiceUpdate(BaseModel):
    party_id: Optional[uuid.UUID] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    lines: Optional[List[InvoiceLineWrite]] = Field(default=None, min_length=1, max_length=200)


class PaymentWrite(BaseModel):
    amount: Decimal = Field(gt=0)
    paid_on: Optional[date] = None
    method: str = Field(default="cash", min_length=1, max_length=30)
    note: Optional[str] = Field(default=None, max_length=255)


class InvoiceLineRead(_Read):
    id: uuid.UUID
    item_id: Optional[uuid.UUID] = None
    position: int
    description: str
    quantity: float
    unit_price: float
    tax_rate: float
    line_subtotal: float
    line_tax: float
    line_total: float


class PaymentRead(_Read):
    id: uuid.UUID
    amount: float
    paid_on: date
    method: str
    note: Optional[str] = None


class PartyBrief(_Read):
    id: uuid.UUID
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    tax_id: Optional[str] = None


class InvoiceSummary(_Read):
    id: uuid.UUID
    kind: str
    number: str
    status: str
    issue_date: date
    due_date: Optional[date] = None
    currency: str
    subtotal: float
    tax_total: float
    total: float
    amount_paid: float
    party: Optional[PartyBrief] = None
    created_at: datetime
    balance_due: float = 0


class InvoiceRead(InvoiceSummary):
    notes: Optional[str] = None
    issued_at: Optional[datetime] = None
    lines: List[InvoiceLineRead]
    payments: List[PaymentRead]


class Page(BaseModel):
    items: list
    total: int
    limit: int
    offset: int
