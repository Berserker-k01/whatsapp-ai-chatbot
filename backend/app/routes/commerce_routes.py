"""Billing & inventory: categories, tax rates, parties, items, invoices, payments."""

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.core.money import currency_decimals
from app.db.session import get_db
from app.schemas.commerce_schema import (
    CategoryRead,
    CategoryWrite,
    InvoiceRead,
    InvoiceSummary,
    InvoiceUpdate,
    InvoiceWrite,
    ItemRead,
    ItemUpdate,
    ItemWrite,
    Page,
    PartyRead,
    PartyUpdate,
    PartyWrite,
    PaymentWrite,
    StockAdjustment,
    TaxRateRead,
    TaxRateWrite,
)
from app.schemas.response_schema import SuccessResponse
from app.services.commerce_service import CommerceService, invoice_whatsapp_text
from app.utils.response_utils import build_success_response
from app.services.shared_number_service import SharedNumberService
from app.whatsapp.channel import sender_for

router = APIRouter(tags=["Commerce"])


def _svc(tenant: Tenant, db: AsyncSession) -> CommerceService:
    return CommerceService(db, tenant.business)


def _invoice(invoice) -> InvoiceRead:
    data = InvoiceRead.model_validate(invoice)
    data.balance_due = float(CommerceService.balance_due(invoice))
    return data


def _ok(message: str, data=None) -> dict:
    return build_success_response(message=message, data=data)


# ---- Summary ----

@router.get("/commerce/summary", response_model=SuccessResponse[dict])
async def summary(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Summary retrieved.", await _svc(tenant, db).dashboard_summary())


# ---- Categories ----

@router.get("/categories", response_model=SuccessResponse[list[CategoryRead]])
async def list_categories(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    rows = await _svc(tenant, db).list_categories()
    return _ok("Categories retrieved.", [CategoryRead.model_validate(c).model_copy(update={"item_count": n}) for c, n in rows])


@router.post("/categories", response_model=SuccessResponse[CategoryRead], status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    category = await _svc(tenant, db).create_category(payload.name, payload.description)
    return _ok("Category created.", CategoryRead.model_validate(category))


@router.put("/categories/{category_id}", response_model=SuccessResponse[CategoryRead])
async def update_category(
    category_id: uuid.UUID, payload: CategoryWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    category = await _svc(tenant, db).update_category(category_id, payload.name, payload.description)
    return _ok("Category updated.", CategoryRead.model_validate(category))


@router.delete("/categories/{category_id}", response_model=SuccessResponse[None])
async def delete_category(category_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_category(category_id)
    return _ok("Category deleted.")


# ---- Tax rates ----

@router.get("/tax-rates", response_model=SuccessResponse[list[TaxRateRead]])
async def list_tax_rates(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Tax rates retrieved.", [TaxRateRead.model_validate(t) for t in await _svc(tenant, db).list_tax_rates()])


@router.post("/tax-rates", response_model=SuccessResponse[TaxRateRead], status_code=status.HTTP_201_CREATED)
async def create_tax_rate(payload: TaxRateWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    tax = await _svc(tenant, db).save_tax_rate(None, payload.name, payload.rate, payload.is_default)
    return _ok("Tax rate created.", TaxRateRead.model_validate(tax))


@router.put("/tax-rates/{tax_id}", response_model=SuccessResponse[TaxRateRead])
async def update_tax_rate(
    tax_id: uuid.UUID, payload: TaxRateWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    tax = await _svc(tenant, db).save_tax_rate(tax_id, payload.name, payload.rate, payload.is_default)
    return _ok("Tax rate updated.", TaxRateRead.model_validate(tax))


@router.delete("/tax-rates/{tax_id}", response_model=SuccessResponse[None])
async def delete_tax_rate(tax_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_tax_rate(tax_id)
    return _ok("Tax rate deleted.")


# ---- Parties ----

@router.get("/parties", response_model=SuccessResponse[Page])
async def list_parties(
    kind: Optional[Literal["customer", "supplier"]] = None,
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await _svc(tenant, db).list_parties(kind, search, limit, offset)
    return _ok("Parties retrieved.", Page(items=[PartyRead.model_validate(r) for r in rows], total=total, limit=limit, offset=offset))


@router.post("/parties", response_model=SuccessResponse[PartyRead], status_code=status.HTTP_201_CREATED)
async def create_party(payload: PartyWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Party created.", PartyRead.model_validate(await _svc(tenant, db).save_party(None, payload.model_dump())))


@router.get("/parties/{party_id}", response_model=SuccessResponse[PartyRead])
async def get_party(party_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Party retrieved.", PartyRead.model_validate(await _svc(tenant, db).get_party(party_id)))


@router.patch("/parties/{party_id}", response_model=SuccessResponse[PartyRead])
async def update_party(
    party_id: uuid.UUID, payload: PartyUpdate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    data = await _svc(tenant, db).save_party(party_id, payload.model_dump(exclude_unset=True))
    return _ok("Party updated.", PartyRead.model_validate(data))


@router.delete("/parties/{party_id}", response_model=SuccessResponse[None])
async def delete_party(party_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_party(party_id)
    return _ok("Party deleted.")


# ---- Items ----

@router.get("/items", response_model=SuccessResponse[Page])
async def list_items(
    search: Optional[str] = Query(default=None, max_length=100),
    category_id: Optional[uuid.UUID] = None,
    low_stock: bool = False,
    active_only: bool = False,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await _svc(tenant, db).list_items(search, category_id, low_stock, active_only, limit, offset)
    return _ok("Items retrieved.", Page(items=[ItemRead.model_validate(r) for r in rows], total=total, limit=limit, offset=offset))


@router.post("/items", response_model=SuccessResponse[ItemRead], status_code=status.HTTP_201_CREATED)
async def create_item(payload: ItemWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Item created.", ItemRead.model_validate(await _svc(tenant, db).save_item(None, payload.model_dump())))


@router.patch("/items/{item_id}", response_model=SuccessResponse[ItemRead])
async def update_item(item_id: uuid.UUID, payload: ItemUpdate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    data = await _svc(tenant, db).save_item(item_id, payload.model_dump(exclude_unset=True))
    return _ok("Item updated.", ItemRead.model_validate(data))


@router.post("/items/{item_id}/adjust-stock", response_model=SuccessResponse[ItemRead])
async def adjust_stock(
    item_id: uuid.UUID, payload: StockAdjustment, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    return _ok("Stock adjusted.", ItemRead.model_validate(await _svc(tenant, db).adjust_stock(item_id, payload.delta)))


@router.delete("/items/{item_id}", response_model=SuccessResponse[None])
async def delete_item(item_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_item(item_id)
    return _ok("Item deleted.")


# ---- Invoices (sales) and bills (purchases) ----

@router.get("/invoices", response_model=SuccessResponse[Page])
async def list_invoices(
    kind: Literal["sale", "purchase"] = "sale",
    status_filter: Optional[Literal["draft", "issued", "partial", "paid", "cancelled", "unpaid"]] = Query(default=None, alias="status"),
    party_id: Optional[uuid.UUID] = None,
    search: Optional[str] = Query(default=None, max_length=100),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await _svc(tenant, db).list_invoices(kind, status_filter, party_id, search, date_from, date_to, limit, offset)
    items = []
    for invoice in rows:
        summary_row = InvoiceSummary.model_validate(invoice)
        summary_row.balance_due = float(CommerceService.balance_due(invoice))
        items.append(summary_row)
    return _ok("Invoices retrieved.", Page(items=items, total=total, limit=limit, offset=offset))


@router.post("/invoices", response_model=SuccessResponse[InvoiceRead], status_code=status.HTTP_201_CREATED)
async def create_invoice(payload: InvoiceWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Invoice created.", _invoice(await _svc(tenant, db).create_invoice(payload)))


@router.get("/invoices/{invoice_id}", response_model=SuccessResponse[InvoiceRead])
async def get_invoice(invoice_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Invoice retrieved.", _invoice(await _svc(tenant, db).get_invoice(invoice_id)))


@router.patch("/invoices/{invoice_id}", response_model=SuccessResponse[InvoiceRead])
async def update_invoice(
    invoice_id: uuid.UUID, payload: InvoiceUpdate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    return _ok("Invoice updated.", _invoice(await _svc(tenant, db).update_invoice(invoice_id, payload)))


@router.post("/invoices/{invoice_id}/issue", response_model=SuccessResponse[InvoiceRead])
async def issue_invoice(invoice_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Invoice issued.", _invoice(await _svc(tenant, db).issue_invoice(invoice_id)))


@router.post("/invoices/{invoice_id}/cancel", response_model=SuccessResponse[InvoiceRead])
async def cancel_invoice(invoice_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    return _ok("Invoice cancelled.", _invoice(await _svc(tenant, db).cancel_invoice(invoice_id)))


@router.delete("/invoices/{invoice_id}", response_model=SuccessResponse[None])
async def delete_invoice(invoice_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_invoice(invoice_id)
    return _ok("Invoice deleted.")


@router.post("/invoices/{invoice_id}/payments", response_model=SuccessResponse[InvoiceRead], status_code=status.HTTP_201_CREATED)
async def add_payment(
    invoice_id: uuid.UUID, payload: PaymentWrite, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    return _ok("Payment recorded.", _invoice(await _svc(tenant, db).add_payment(invoice_id, payload)))


@router.delete("/invoices/{invoice_id}/payments/{payment_id}", response_model=SuccessResponse[InvoiceRead])
async def delete_payment(
    invoice_id: uuid.UUID, payment_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    return _ok("Payment removed.", _invoice(await _svc(tenant, db).delete_payment(invoice_id, payment_id)))


@router.post("/invoices/{invoice_id}/send-whatsapp", response_model=SuccessResponse[None])
async def send_invoice_whatsapp(invoice_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    """
    Sends the invoice summary as a WhatsApp text. Meta only delivers free
    text inside the 24-hour window after the customer's last message;
    outside it the API refuses and this returns 502.
    """
    invoice = await _svc(tenant, db).get_invoice(invoice_id)
    phone = invoice.party.phone if invoice.party else None
    if not phone:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This party has no phone number")
    if invoice.status == "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Issue the invoice before sending it")
    business = tenant.business
    places = currency_decimals(invoice.currency)

    def fmt(value) -> str:
        return f"{Decimal(value):,.{places}f} {invoice.currency}"

    text = invoice_whatsapp_text(invoice, business, fmt)
    to = re.sub(r"\D", "", phone)
    await sender_for(db, business).send_text(to=to, body=text)
    await SharedNumberService(db).attach_if_shared(business, to)
    return _ok("Invoice sent on WhatsApp.")
