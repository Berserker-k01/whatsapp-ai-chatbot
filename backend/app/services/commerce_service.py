"""
Billing and inventory for one business.

Rules:
- Invoice numbers are sequential per business and kind: INV-00001 for
  sales, BILL-00001 for purchase bills. Drafts get their number at
  creation so it never changes.
- Only drafts can be edited or deleted. Issuing moves stock (sales take
  it out, purchases put it in and update the item's purchase price);
  cancelling an issued invoice puts the stock back. An invoice with
  payments must have them removed before it can be cancelled.
- Line amounts are rounded to the currency's minor unit, and each line
  keeps a snapshot of description, price, tax rate and cost.
- Status follows payments: issued -> partial -> paid.
"""

import re
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import Select, and_, case, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.money import round_money
from app.models.business import Business
from app.models.commerce import Category, Invoice, InvoiceLine, Item, Party, Payment, TaxRate

NUMBER_PREFIX = {"sale": "INV-", "purchase": "BILL-"}
OPEN_STATUSES = ("issued", "partial")
COUNTED_STATUSES = ("issued", "partial", "paid")  # real sales/purchases (not drafts, not cancelled)


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def _bad(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def business_today(business: Business) -> date:
    try:
        tz = ZoneInfo(business.timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        tz = timezone.utc
    return datetime.now(tz).date()


def _clean(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    text = text.strip()
    return text or None


class CommerceService:
    def __init__(self, session: AsyncSession, business: Business) -> None:
        self.session = session
        self.business = business
        self.business_id = business.id

    # ------------------------------------------------------------------ helpers

    async def _get(self, model, obj_id: uuid.UUID, what: str):
        obj = await self.session.get(model, obj_id)
        if obj is None or obj.business_id != self.business_id:
            raise _not_found(what)
        return obj

    async def _check_ref(self, model, obj_id: Optional[uuid.UUID], what: str) -> None:
        if obj_id is not None:
            await self._get(model, obj_id, what)

    # --------------------------------------------------------------- categories

    async def list_categories(self) -> list[tuple[Category, int]]:
        counts = (
            select(Item.category_id, func.count(Item.id).label("n"))
            .where(Item.business_id == self.business_id)
            .group_by(Item.category_id)
            .subquery()
        )
        rows = await self.session.execute(
            select(Category, func.coalesce(counts.c.n, 0))
            .outerjoin(counts, counts.c.category_id == Category.id)
            .where(Category.business_id == self.business_id)
            .order_by(Category.name)
        )
        return [(c, int(n)) for c, n in rows.all()]

    async def create_category(self, name: str, description: Optional[str]) -> Category:
        category = Category(business_id=self.business_id, name=name.strip(), description=_clean(description))
        self.session.add(category)
        await self.session.commit()
        return category

    async def update_category(self, category_id: uuid.UUID, name: str, description: Optional[str]) -> Category:
        category = await self._get(Category, category_id, "Category")
        category.name = name.strip()
        category.description = _clean(description)
        await self.session.commit()
        return category

    async def delete_category(self, category_id: uuid.UUID) -> None:
        category = await self._get(Category, category_id, "Category")
        await self.session.execute(
            Item.__table__.update().where(Item.category_id == category.id).values(category_id=None)
        )
        await self.session.delete(category)
        await self.session.commit()

    # ---------------------------------------------------------------- tax rates

    async def list_tax_rates(self) -> list[TaxRate]:
        result = await self.session.execute(
            select(TaxRate).where(TaxRate.business_id == self.business_id).order_by(TaxRate.rate, TaxRate.name)
        )
        return list(result.scalars())

    async def _clear_default_tax(self, keep: uuid.UUID) -> None:
        await self.session.execute(
            TaxRate.__table__.update()
            .where(TaxRate.business_id == self.business_id, TaxRate.id != keep)
            .values(is_default=False)
        )

    async def save_tax_rate(self, tax_id: Optional[uuid.UUID], name: str, rate: Decimal, is_default: bool) -> TaxRate:
        if tax_id is None:
            tax = TaxRate(business_id=self.business_id)
            self.session.add(tax)
        else:
            tax = await self._get(TaxRate, tax_id, "Tax rate")
        tax.name, tax.rate, tax.is_default = name.strip(), rate, is_default
        await self.session.flush()
        if is_default:
            await self._clear_default_tax(keep=tax.id)
        await self.session.commit()
        await self.session.refresh(tax)
        return tax

    async def delete_tax_rate(self, tax_id: uuid.UUID) -> None:
        tax = await self._get(TaxRate, tax_id, "Tax rate")
        await self.session.execute(Item.__table__.update().where(Item.tax_rate_id == tax.id).values(tax_rate_id=None))
        await self.session.delete(tax)
        await self.session.commit()

    # ------------------------------------------------------------------ parties

    async def _balances(self, party_ids: Optional[Iterable[uuid.UUID]] = None) -> dict:
        """party_id -> {'sale': outstanding, 'purchase': outstanding, 'count': n}"""
        query = (
            select(
                Invoice.party_id,
                Invoice.kind,
                func.sum(case((Invoice.status.in_(OPEN_STATUSES), Invoice.total - Invoice.amount_paid), else_=0)),
                func.count(Invoice.id),
            )
            .where(Invoice.business_id == self.business_id, Invoice.party_id.is_not(None))
            .group_by(Invoice.party_id, Invoice.kind)
        )
        if party_ids is not None:
            query = query.where(Invoice.party_id.in_(list(party_ids)))
        out: dict = defaultdict(lambda: {"sale": Decimal(0), "purchase": Decimal(0), "count": 0})
        for party_id, kind, outstanding, count in (await self.session.execute(query)).all():
            out[party_id][kind] = Decimal(outstanding or 0)
            out[party_id]["count"] += int(count)
        return out

    def _party_dict(self, party: Party, balances: dict) -> dict:
        b = balances.get(party.id, {"sale": Decimal(0), "purchase": Decimal(0), "count": 0})
        opening = Decimal(party.opening_balance or 0)
        receivable = b["sale"] + (opening if party.kind != "supplier" else 0)
        payable = b["purchase"] + (opening if party.kind == "supplier" else 0)
        return {
            **{c.key: getattr(party, c.key) for c in Party.__table__.columns},
            "receivable": float(receivable),
            "payable": float(payable),
            "invoice_count": b["count"],
        }

    async def list_parties(self, kind: Optional[str], search: Optional[str], limit: int, offset: int) -> tuple[list[dict], int]:
        query: Select = select(Party).where(Party.business_id == self.business_id)
        if kind in ("customer", "supplier"):
            query = query.where(Party.kind.in_((kind, "both")))
        if search:
            like = f"%{search.strip()}%"
            query = query.where(or_(Party.name.ilike(like), Party.phone.ilike(like), Party.email.ilike(like)))
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        parties = list((await self.session.execute(query.order_by(Party.name).limit(limit).offset(offset))).scalars())
        balances = await self._balances(p.id for p in parties)
        return [self._party_dict(p, balances) for p in parties], int(total or 0)

    async def get_party(self, party_id: uuid.UUID) -> dict:
        party = await self._get(Party, party_id, "Party")
        return self._party_dict(party, await self._balances([party.id]))

    async def save_party(self, party_id: Optional[uuid.UUID], fields: dict) -> dict:
        if party_id is None:
            party = Party(business_id=self.business_id)
            self.session.add(party)
        else:
            party = await self._get(Party, party_id, "Party")
        for key, value in fields.items():
            setattr(party, key, value.strip() or None if isinstance(value, str) and key != "name" else value)
        if isinstance(fields.get("name"), str):
            party.name = fields["name"].strip()
        await self.session.commit()
        return await self.get_party(party.id)

    async def delete_party(self, party_id: uuid.UUID) -> None:
        party = await self._get(Party, party_id, "Party")
        used = await self.session.scalar(select(func.count(Invoice.id)).where(Invoice.party_id == party.id))
        if used:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This party has invoices and cannot be deleted")
        await self.session.delete(party)
        await self.session.commit()

    # -------------------------------------------------------------------- items

    @staticmethod
    def item_dict(item: Item) -> dict:
        data = {c.key: getattr(item, c.key) for c in Item.__table__.columns}
        data["low_stock"] = item.kind == "product" and Decimal(item.stock_quantity or 0) <= Decimal(item.low_stock_threshold or 0)
        return data

    async def list_items(
        self, search: Optional[str], category_id: Optional[uuid.UUID], low_stock: bool, active_only: bool, limit: int, offset: int
    ) -> tuple[list[dict], int]:
        query: Select = select(Item).where(Item.business_id == self.business_id)
        if search:
            like = f"%{search.strip()}%"
            query = query.where(or_(Item.name.ilike(like), Item.sku.ilike(like)))
        if category_id:
            query = query.where(Item.category_id == category_id)
        if low_stock:
            query = query.where(Item.kind == "product", Item.stock_quantity <= Item.low_stock_threshold)
        if active_only:
            query = query.where(Item.is_active.is_(True))
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        items = (await self.session.execute(query.order_by(Item.name).limit(limit).offset(offset))).scalars()
        return [self.item_dict(i) for i in items], int(total or 0)

    async def save_item(self, item_id: Optional[uuid.UUID], fields: dict) -> dict:
        await self._check_ref(Category, fields.get("category_id"), "Category")
        await self._check_ref(TaxRate, fields.get("tax_rate_id"), "Tax rate")
        if item_id is None:
            item = Item(business_id=self.business_id)
            self.session.add(item)
        else:
            item = await self._get(Item, item_id, "Item")
        for key, value in fields.items():
            if isinstance(value, str):
                value = value.strip() or (None if key in ("sku", "description") else value.strip())
            setattr(item, key, value)
        await self.session.commit()
        await self.session.refresh(item)
        return self.item_dict(item)

    async def adjust_stock(self, item_id: uuid.UUID, delta: Decimal) -> dict:
        item = await self._get(Item, item_id, "Item")
        if item.kind != "product":
            raise _bad("Services have no stock")
        item.stock_quantity = Decimal(item.stock_quantity or 0) + delta
        await self.session.commit()
        await self.session.refresh(item)
        return self.item_dict(item)

    async def delete_item(self, item_id: uuid.UUID) -> None:
        item = await self._get(Item, item_id, "Item")
        used = await self.session.scalar(select(func.count(InvoiceLine.id)).where(InvoiceLine.item_id == item.id))
        if used:
            # Keep history intact: an item used on invoices is archived instead of deleted.
            item.is_active = False
        else:
            await self.session.delete(item)
        await self.session.commit()

    # ----------------------------------------------------------------- invoices

    def _invoice_query(self) -> Select:
        return select(Invoice).options(
            selectinload(Invoice.lines), selectinload(Invoice.payments), selectinload(Invoice.party)
        ).where(Invoice.business_id == self.business_id)

    async def get_invoice(self, invoice_id: uuid.UUID) -> Invoice:
        query = self._invoice_query().where(Invoice.id == invoice_id).execution_options(populate_existing=True)
        invoice = (await self.session.execute(query)).scalar_one_or_none()
        if invoice is None:
            raise _not_found("Invoice")
        return invoice

    @staticmethod
    def balance_due(invoice: Invoice) -> Decimal:
        if invoice.status in ("draft", "cancelled"):
            return Decimal(0)
        return Decimal(invoice.total) - Decimal(invoice.amount_paid)

    async def list_invoices(
        self,
        kind: str,
        status_filter: Optional[str],
        party_id: Optional[uuid.UUID],
        search: Optional[str],
        date_from: Optional[date],
        date_to: Optional[date],
        limit: int,
        offset: int,
    ) -> tuple[list[Invoice], int]:
        query = select(Invoice).options(selectinload(Invoice.party)).where(
            Invoice.business_id == self.business_id, Invoice.kind == kind
        )
        if status_filter == "unpaid":
            query = query.where(Invoice.status.in_(OPEN_STATUSES))
        elif status_filter:
            query = query.where(Invoice.status == status_filter)
        if party_id:
            query = query.where(Invoice.party_id == party_id)
        if date_from:
            query = query.where(Invoice.issue_date >= date_from)
        if date_to:
            query = query.where(Invoice.issue_date <= date_to)
        if search:
            like = f"%{search.strip()}%"
            query = query.outerjoin(Party, Party.id == Invoice.party_id).where(
                or_(Invoice.number.ilike(like), Party.name.ilike(like))
            )
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = await self.session.execute(
            query.order_by(Invoice.issue_date.desc(), Invoice.number.desc()).limit(limit).offset(offset)
        )
        return list(rows.scalars()), int(total or 0)

    async def _next_number(self, kind: str) -> str:
        prefix = NUMBER_PREFIX[kind]
        numbers = await self.session.scalars(
            select(Invoice.number).where(Invoice.business_id == self.business_id, Invoice.kind == kind)
        )
        highest = 0
        for number in numbers:
            match = re.search(r"(\d+)$", number)
            if match:
                highest = max(highest, int(match.group(1)))
        return f"{prefix}{highest + 1:05d}"

    async def _build_lines(self, invoice: Invoice, lines_in: list) -> None:
        item_ids = {line.item_id for line in lines_in if line.item_id}
        items: dict = {}
        if item_ids:
            found = await self.session.scalars(
                select(Item).where(Item.business_id == self.business_id, Item.id.in_(item_ids))
            )
            items = {i.id: i for i in found}
            if len(items) != len(item_ids):
                raise _not_found("Item")
        tax_ids = {i.tax_rate_id for i in items.values() if i.tax_rate_id}
        taxes: dict = {}
        if tax_ids:
            taxes = {t.id: t for t in await self.session.scalars(select(TaxRate).where(TaxRate.id.in_(tax_ids)))}

        currency = invoice.currency
        invoice.lines.clear()
        subtotal = tax_total = Decimal(0)
        for position, line in enumerate(lines_in):
            item = items.get(line.item_id) if line.item_id else None
            description = _clean(line.description) or (item.name if item else None)
            if not description:
                raise _bad("Each line needs an item or a description")
            if line.unit_price is not None:
                unit_price = line.unit_price
            elif item is not None:
                unit_price = item.sale_price if invoice.kind == "sale" else item.purchase_price
            else:
                raise _bad("Each line without an item needs a unit price")
            if line.tax_rate is not None:
                rate = line.tax_rate
            elif item is not None and item.tax_rate_id in taxes:
                rate = taxes[item.tax_rate_id].rate
            else:
                rate = Decimal(0)
            unit_cost = (item.purchase_price if item else Decimal(0)) if invoice.kind == "sale" else unit_price
            line_subtotal = round_money(Decimal(line.quantity) * Decimal(unit_price), currency)
            line_tax = round_money(line_subtotal * Decimal(rate) / 100, currency)
            invoice.lines.append(
                InvoiceLine(
                    item_id=item.id if item else None,
                    position=position,
                    description=description[:255],
                    quantity=line.quantity,
                    unit_price=unit_price,
                    tax_rate=rate,
                    unit_cost=unit_cost or 0,
                    line_subtotal=line_subtotal,
                    line_tax=line_tax,
                    line_total=line_subtotal + line_tax,
                )
            )
            subtotal += line_subtotal
            tax_total += line_tax
        invoice.subtotal, invoice.tax_total, invoice.total = subtotal, tax_total, subtotal + tax_total

    async def create_invoice(self, payload) -> Invoice:
        await self._check_ref(Party, payload.party_id, "Party")
        today = business_today(self.business)
        invoice = Invoice(
            business_id=self.business_id,
            kind=payload.kind,
            number=await self._next_number(payload.kind),
            party_id=payload.party_id,
            status="draft",
            issue_date=payload.issue_date or today,
            due_date=payload.due_date,
            currency=self.business.currency,
            notes=_clean(payload.notes),
            amount_paid=0,
            lines=[],
            payments=[],
        )
        await self._build_lines(invoice, payload.lines)
        self.session.add(invoice)
        await self.session.flush()
        if payload.issue:
            await self._apply_issue(invoice)
        await self.session.commit()
        return await self.get_invoice(invoice.id)

    async def update_invoice(self, invoice_id: uuid.UUID, payload) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != "draft":
            raise _bad("Only draft invoices can be edited")
        fields = payload.model_dump(exclude_unset=True, exclude={"lines"})
        if "party_id" in fields:
            await self._check_ref(Party, fields["party_id"], "Party")
        for key, value in fields.items():
            if key == "issue_date" and value is None:
                continue
            setattr(invoice, key, _clean(value) if key == "notes" else value)
        if payload.lines is not None:
            await self._build_lines(invoice, payload.lines)
        await self.session.commit()
        return await self.get_invoice(invoice_id)

    async def _move_stock(self, invoice: Invoice, direction: int) -> None:
        """direction=+1 applies the invoice's effect on stock, -1 reverts it."""
        sign = -1 if invoice.kind == "sale" else 1
        item_ids = [line.item_id for line in invoice.lines if line.item_id]
        if not item_ids:
            return
        items = {i.id: i for i in await self.session.scalars(select(Item).where(Item.id.in_(item_ids)))}
        for line in invoice.lines:
            item = items.get(line.item_id)
            if item is None or item.kind != "product":
                continue
            item.stock_quantity = Decimal(item.stock_quantity or 0) + sign * direction * Decimal(line.quantity)
            if invoice.kind == "purchase" and direction > 0:
                item.purchase_price = line.unit_price

    async def _apply_issue(self, invoice: Invoice) -> None:
        await self._move_stock(invoice, +1)
        invoice.status = "paid" if Decimal(invoice.total) <= 0 else "issued"
        invoice.issued_at = datetime.now(timezone.utc)

    async def issue_invoice(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != "draft":
            raise _bad("Only draft invoices can be issued")
        await self._apply_issue(invoice)
        await self.session.commit()
        return await self.get_invoice(invoice.id)

    async def cancel_invoice(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status == "cancelled":
            return invoice
        if invoice.payments:
            raise _bad("Remove the payments before cancelling this invoice")
        if invoice.status != "draft":
            await self._move_stock(invoice, -1)
        invoice.status = "cancelled"
        await self.session.commit()
        return await self.get_invoice(invoice.id)

    async def delete_invoice(self, invoice_id: uuid.UUID) -> None:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status != "draft":
            raise _bad("Only draft invoices can be deleted; cancel issued invoices instead")
        await self.session.delete(invoice)
        await self.session.commit()

    def _refresh_paid_status(self, invoice: Invoice) -> None:
        paid = sum((Decimal(p.amount) for p in invoice.payments), Decimal(0))
        invoice.amount_paid = paid
        if paid >= Decimal(invoice.total):
            invoice.status = "paid"
        elif paid > 0:
            invoice.status = "partial"
        else:
            invoice.status = "issued"

    async def add_payment(self, invoice_id: uuid.UUID, payload) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        if invoice.status not in OPEN_STATUSES:
            raise _bad("Payments can only be recorded on issued, unpaid invoices")
        amount = round_money(payload.amount, invoice.currency)
        if amount <= 0 or amount > self.balance_due(invoice):
            raise _bad("The payment exceeds the balance due")
        invoice.payments.append(
            Payment(
                amount=amount,
                paid_on=payload.paid_on or business_today(self.business),
                method=payload.method.strip(),
                note=_clean(payload.note),
            )
        )
        self._refresh_paid_status(invoice)
        await self.session.commit()
        return await self.get_invoice(invoice.id)

    async def delete_payment(self, invoice_id: uuid.UUID, payment_id: uuid.UUID) -> Invoice:
        invoice = await self.get_invoice(invoice_id)
        payment = next((p for p in invoice.payments if p.id == payment_id), None)
        if payment is None:
            raise _not_found("Payment")
        invoice.payments.remove(payment)
        self._refresh_paid_status(invoice)
        await self.session.commit()
        return await self.get_invoice(invoice.id)

    # ---------------------------------------------------------------- summaries

    async def _sales_between(self, start: date, end: date) -> Decimal:
        value = await self.session.scalar(
            select(func.coalesce(func.sum(Invoice.total), 0)).where(
                Invoice.business_id == self.business_id,
                Invoice.kind == "sale",
                Invoice.status.in_(COUNTED_STATUSES),
                Invoice.issue_date >= start,
                Invoice.issue_date <= end,
            )
        )
        return Decimal(value or 0)

    async def dashboard_summary(self) -> dict:
        today = business_today(self.business)
        open_totals = dict(
            (
                await self.session.execute(
                    select(Invoice.kind, func.coalesce(func.sum(Invoice.total - Invoice.amount_paid), 0))
                    .where(Invoice.business_id == self.business_id, Invoice.status.in_(OPEN_STATUSES))
                    .group_by(Invoice.kind)
                )
            ).all()
        )
        low_stock = await self.session.scalar(
            select(func.count(Item.id)).where(
                Item.business_id == self.business_id,
                Item.is_active.is_(True),
                Item.kind == "product",
                Item.stock_quantity <= Item.low_stock_threshold,
            )
        )
        item_count = await self.session.scalar(
            select(func.count(Item.id)).where(Item.business_id == self.business_id, Item.is_active.is_(True))
        )
        start = today - timedelta(days=13)
        rows = await self.session.execute(
            select(Invoice.issue_date, func.sum(Invoice.total))
            .where(
                Invoice.business_id == self.business_id,
                Invoice.kind == "sale",
                Invoice.status.in_(COUNTED_STATUSES),
                Invoice.issue_date >= start,
            )
            .group_by(Invoice.issue_date)
        )
        by_day = {d if isinstance(d, date) else date.fromisoformat(str(d)): Decimal(v or 0) for d, v in rows.all()}
        return {
            "currency": self.business.currency,
            "today": today.isoformat(),
            "sales_today": float(await self._sales_between(today, today)),
            "sales_yesterday": float(await self._sales_between(today - timedelta(days=1), today - timedelta(days=1))),
            "sales_month": float(await self._sales_between(today.replace(day=1), today)),
            "receivable": float(Decimal(open_totals.get("sale", 0) or 0)),
            "payable": float(Decimal(open_totals.get("purchase", 0) or 0)),
            "low_stock_items": int(low_stock or 0),
            "item_count": int(item_count or 0),
            "daily_sales": [
                {"date": (start + timedelta(days=i)).isoformat(), "total": float(by_day.get(start + timedelta(days=i), 0))}
                for i in range(14)
            ],
        }

    async def catalog_for_ai(self, limit: int = 60) -> list[Item]:
        rows = await self.session.scalars(
            select(Item)
            .where(Item.business_id == self.business_id, Item.is_active.is_(True))
            .order_by(Item.name)
            .limit(limit)
        )
        return list(rows)


def invoice_whatsapp_text(invoice: Invoice, business: Business, fmt) -> str:
    """Plain-text invoice summary sent to the customer on WhatsApp. `fmt` formats money."""
    title = "Invoice" if invoice.kind == "sale" else "Purchase bill"
    lines = [f"*{business.name}*", f"{title} {invoice.number} — {invoice.issue_date.isoformat()}", ""]
    for line in invoice.lines:
        qty = f"{Decimal(line.quantity).normalize():f}"
        lines.append(f"• {line.description} × {qty} = {fmt(line.line_total)}")
    lines += ["", f"Subtotal: {fmt(invoice.subtotal)}", f"Tax: {fmt(invoice.tax_total)}", f"*Total: {fmt(invoice.total)}*"]
    if Decimal(invoice.amount_paid) > 0:
        lines.append(f"Paid: {fmt(invoice.amount_paid)}")
    due = CommerceService.balance_due(invoice)
    if due > 0:
        lines.append(f"Balance due: {fmt(due)}")
        if invoice.due_date:
            lines.append(f"Due date: {invoice.due_date.isoformat()}")
    return "\n".join(lines)
