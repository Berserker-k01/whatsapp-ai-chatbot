"""Sales reports for one business (issued, partial and paid invoices; drafts and cancelled ones excluded)."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.commerce import Invoice, InvoiceLine, Item, Party
from app.services.commerce_service import COUNTED_STATUSES

MAX_DAYS = 366


def _d(value) -> float:
    return float(Decimal(value or 0))


def _as_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


class ReportService:
    def __init__(self, session: AsyncSession, business_id: uuid.UUID) -> None:
        self.session = session
        self.business_id = business_id

    def _scope(self, kind: str, start: date, end: date):
        return (
            Invoice.business_id == self.business_id,
            Invoice.kind == kind,
            Invoice.status.in_(COUNTED_STATUSES),
            Invoice.issue_date >= start,
            Invoice.issue_date <= end,
        )

    async def sales(self, start: date, end: date, top: int = 10) -> dict:
        if end < start:
            start, end = end, start
        if (end - start).days >= MAX_DAYS:
            start = end - timedelta(days=MAX_DAYS - 1)
        scope = self._scope("sale", start, end)

        count, subtotal, tax, total, paid = (
            await self.session.execute(
                select(
                    func.count(Invoice.id),
                    func.coalesce(func.sum(Invoice.subtotal), 0),
                    func.coalesce(func.sum(Invoice.tax_total), 0),
                    func.coalesce(func.sum(Invoice.total), 0),
                    func.coalesce(func.sum(Invoice.amount_paid), 0),
                ).where(*scope)
            )
        ).one()
        cost = await self.session.scalar(
            select(func.coalesce(func.sum(InvoiceLine.quantity * InvoiceLine.unit_cost), 0))
            .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
            .where(*scope)
        )
        purchases = await self.session.scalar(
            select(func.coalesce(func.sum(Invoice.total), 0)).where(*self._scope("purchase", start, end))
        )

        by_day = {
            _as_date(day): _d(value)
            for day, value in (
                await self.session.execute(select(Invoice.issue_date, func.sum(Invoice.total)).where(*scope).group_by(Invoice.issue_date))
            ).all()
        }
        days = (end - start).days + 1
        daily = [{"date": (start + timedelta(days=i)).isoformat(), "total": by_day.get(start + timedelta(days=i), 0.0)} for i in range(days)]

        item_name = func.coalesce(Item.name, InvoiceLine.description)
        top_items = [
            {"name": name, "quantity": _d(qty), "revenue": _d(revenue), "profit": _d(revenue) - _d(line_cost)}
            for name, qty, revenue, line_cost in (
                await self.session.execute(
                    select(
                        item_name,
                        func.sum(InvoiceLine.quantity),
                        func.sum(InvoiceLine.line_subtotal),
                        func.sum(InvoiceLine.quantity * InvoiceLine.unit_cost),
                    )
                    .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
                    .outerjoin(Item, Item.id == InvoiceLine.item_id)
                    .where(*scope)
                    .group_by(item_name)
                    .order_by(func.sum(InvoiceLine.line_subtotal).desc())
                    .limit(top)
                )
            ).all()
        ]
        top_customers = [
            {"name": name, "invoices": int(n), "total": _d(value), "outstanding": _d(value) - _d(paid_sum)}
            for name, n, value, paid_sum in (
                await self.session.execute(
                    select(Party.name, func.count(Invoice.id), func.sum(Invoice.total), func.sum(Invoice.amount_paid))
                    .join(Party, Party.id == Invoice.party_id)
                    .where(*scope)
                    .group_by(Party.id, Party.name)
                    .order_by(func.sum(Invoice.total).desc())
                    .limit(top)
                )
            ).all()
        ]
        return {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "invoice_count": int(count),
            "subtotal": _d(subtotal),
            "tax": _d(tax),
            "total": _d(total),
            "paid": _d(paid),
            "outstanding": _d(total) - _d(paid),
            "cost": _d(cost),
            "gross_profit": _d(subtotal) - _d(cost),
            "purchases": _d(purchases),
            "average_invoice": _d(total) / int(count) if count else 0.0,
            "daily": daily,
            "top_items": top_items,
            "top_customers": top_customers,
        }
