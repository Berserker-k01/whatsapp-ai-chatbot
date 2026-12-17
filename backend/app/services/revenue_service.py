"""
Super-admin revenue snapshot: money collected, current subscriptions, MRR/ARR, and every client.

What counts as money: completed *live* payments, either through Tchin or recorded by the admin when
assigning a plan (cash, bank transfer; provider "manual"). Test payments are reported separately and
never mixed in. A plan assigned without an amount is complimentary: it is an active subscription, but
it adds nothing to the revenue, the MRR or the paying clients.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import AccountRole, CreditReason
from app.models.account import Account
from app.models.business import Business
from app.models.credit_purchase import CreditPurchase
from app.models.credit_transaction import CreditTransaction
from app.models.plan import Plan
from app.services.subscription_service import RENEW_SOON_DAYS, _aware, utcnow

SERIES_MONTHS = 12
# A payment is marked completed just before the period it buys starts.
PAYMENT_TOLERANCE = timedelta(minutes=10)


def _month_start(when: datetime) -> datetime:
    return when.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _shift_month(month_start: datetime, months: int) -> datetime:
    index = month_start.year * 12 + month_start.month - 1 + months
    return month_start.replace(year=index // 12, month=index % 12 + 1)


def _monthly_equivalent(price: int, period_days: int) -> int:
    if price <= 0 or period_days <= 0:
        return 0
    return round(price * 30 / period_days)


def _paid_at(purchase: CreditPurchase) -> datetime:
    return _aware(purchase.completed_at) or _aware(purchase.created_at) or utcnow()


def _net(purchase: CreditPurchase) -> int:
    if purchase.net is not None:
        return purchase.net
    return purchase.amount - (purchase.fee or 0)


def _empty_totals() -> Dict[str, int]:
    return {"amount": 0, "subscriptions": 0, "packs": 0, "net": 0, "count": 0, "new_customers": 0, "renewals": 0}


class RevenueService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def snapshot(self) -> Dict[str, Any]:
        now = utcnow()
        month_start = _month_start(now)
        prev_month = _shift_month(month_start, -1)

        plans = {p.id: p for p in (await self.session.execute(select(Plan))).scalars().all()}
        businesses = list((await self.session.execute(select(Business))).scalars().all())
        owners: Dict[UUID, Any] = {}
        for row in (
            await self.session.execute(
                select(Account.business_id, Account.email, Account.full_name)
                .where(Account.role == AccountRole.OWNER.value, Account.business_id.is_not(None))
                .order_by(Account.created_at)
            )
        ).all():
            owners.setdefault(row.business_id, row)
        usage = dict(
            (
                await self.session.execute(
                    select(CreditTransaction.business_id, func.count(CreditTransaction.id))
                    .where(CreditTransaction.reason == CreditReason.AI_REPLY.value, CreditTransaction.created_at >= now - timedelta(days=30))
                    .group_by(CreditTransaction.business_id)
                )
            )
            .tuples()
            .all()
        )
        unfinished = (
            await self.session.execute(
                select(func.count(CreditPurchase.id)).where(
                    CreditPurchase.status != "completed",
                    CreditPurchase.env != "test",
                    CreditPurchase.provider != "manual",
                    CreditPurchase.created_at >= now - timedelta(days=30),
                )
            )
        ).scalar_one()

        completed = list((await self.session.execute(select(CreditPurchase).where(CreditPurchase.status == "completed"))).scalars().all())
        completed.sort(key=_paid_at)
        live = [p for p in completed if p.env != "test"]
        live_by_business: Dict[UUID, List[CreditPurchase]] = defaultdict(list)
        for p in live:
            live_by_business[p.business_id].append(p)
        test_by_business: Dict[UUID, int] = defaultdict(int)
        for p in completed:
            if p.env == "test":
                test_by_business[p.business_id] += p.amount

        # ---- Money over time (payments are in chronological order) ----
        total = _empty_totals()
        months = {_shift_month(month_start, i).strftime("%Y-%m"): _empty_totals() for i in range(1 - SERIES_MONTHS, 1)}
        years: Dict[int, Dict[str, int]] = {now.year: _empty_totals()}
        prev_collected = 0
        fees = manual = fees_unknown = 0
        subscribed_before: set = set()
        for p in live:
            when = _paid_at(p)
            subscription = p.kind == "subscription"
            first = subscription and p.business_id not in subscribed_before
            if subscription:
                subscribed_before.add(p.business_id)
            fees += p.amount - _net(p)
            if p.provider == "manual":
                manual += p.amount
            elif p.fee is None and p.net is None:
                fees_unknown += 1
            if prev_month <= when < month_start:
                prev_collected += p.amount
            for bucket in (total, months.get(when.strftime("%Y-%m")), years.setdefault(when.year, _empty_totals())):
                if bucket is None:
                    continue
                bucket["amount"] += p.amount
                bucket["subscriptions" if subscription else "packs"] += p.amount
                bucket["net"] += _net(p)
                bucket["count"] += 1
                if subscription:
                    bucket["new_customers" if first else "renewals"] += 1

        # ---- Clients ----
        mrr = active = paying = complimentary = expired = never = expiring_soon = lost_month = due_30d = 0
        by_plan: Dict[Optional[UUID], Dict[str, int]] = defaultdict(lambda: {"active": 0, "paying": 0, "mrr": 0, "collected": 0})
        for p in live:
            if p.kind == "subscription":
                by_plan[p.plan_id]["collected"] += p.amount

        customers: List[Dict[str, Any]] = []
        for b in businesses:
            plan = plans.get(b.plan_id) if b.plan_id else None
            status = b.subscription_status
            ends = _aware(b.subscription_ends_at)
            started = _aware(b.subscription_started_at)
            payments = live_by_business.get(b.id, [])
            subscriptions = [p for p in payments if p.kind == "subscription"]

            # Paying now: the running subscription was paid for, not offered.
            current = [p for p in subscriptions if p.plan_id == b.plan_id and (started is None or _paid_at(p) >= started - PAYMENT_TOLERANCE)]
            is_paying = status == "active" and bool(current)
            monthly = 0
            if is_paying and plan:
                # A plan that is not sold online has no list price: what was paid for it is used instead.
                price = plan.price or round(current[-1].amount * plan.credits / max(current[-1].credits, 1))
                monthly = _monthly_equivalent(price, plan.period_days)
                if ends - now <= timedelta(days=30):
                    due_30d += price

            days_left = max(0, (ends - now).days) if status == "active" and ends else None
            renew_soon = status == "active" and ends is not None and ends - now <= timedelta(days=RENEW_SOON_DAYS)
            if status == "active":
                active += 1
                by_plan[b.plan_id]["active"] += 1
                if is_paying:
                    paying += 1
                    mrr += monthly
                    by_plan[b.plan_id]["paying"] += 1
                    by_plan[b.plan_id]["mrr"] += monthly
                else:
                    complimentary += 1
                expiring_soon += renew_soon
            elif status == "expired":
                expired += 1
                if subscriptions and ends >= month_start:
                    lost_month += 1
            else:
                never += 1

            if is_paying:
                source = "paying"
            elif status == "active":
                source = "test" if test_by_business.get(b.id) else "complimentary"
            elif payments:
                source = "former"
            else:
                source = "none"

            owner = owners.get(b.id)
            last = payments[-1] if payments else None
            customers.append(
                {
                    "business_id": b.id,
                    "business_name": b.name,
                    "owner_name": owner.full_name if owner else None,
                    "owner_email": owner.email if owner else None,
                    "country": b.country,
                    "business_status": b.status,
                    "joined_at": _aware(b.created_at),
                    "subscription_status": status,
                    "plan_id": b.plan_id,
                    "plan_name": plan.name if plan else (b.plan if b.plan_id else None),
                    "started_at": started,
                    "ends_at": ends,
                    "days_left": days_left,
                    "renew_soon": renew_soon,
                    "monthly_equivalent": monthly,
                    "source": source,
                    "paid_all": sum(p.amount for p in payments),
                    "paid_year": sum(p.amount for p in payments if _paid_at(p).year == now.year),
                    "paid_month": sum(p.amount for p in payments if _paid_at(p) >= month_start),
                    "paid_subscriptions": sum(p.amount for p in subscriptions),
                    "paid_packs": sum(p.amount for p in payments if p.kind != "subscription"),
                    "net": sum(_net(p) for p in payments),
                    "purchase_count": len(payments),
                    "test_paid": test_by_business.get(b.id, 0),
                    "last_paid_at": _paid_at(last) if last else None,
                    "last_method": last.method if last else None,
                    "credits_left": b.total_credits,
                    "ai_replies_30d": usage.get(b.id, 0),
                }
            )
        customers.sort(key=lambda row: (-row["paid_all"], -row["monthly_equivalent"], row["business_name"].lower()))

        plan_rows = [
            {
                "plan_id": plan_id,
                "name": plans[plan_id].name if plan_id in plans else "—",
                "price": plans[plan_id].price if plan_id in plans else 0,
                "period_days": plans[plan_id].period_days if plan_id in plans else 0,
                **stats,
            }
            for plan_id, stats in by_plan.items()
        ]
        plan_rows.sort(key=lambda row: (-row["mrr"], -row["collected"], -row["active"], row["name"]))

        ever_paid = len(live_by_business)
        churn_base = paying + lost_month
        this_month = months[month_start.strftime("%Y-%m")]
        return {
            "currency": "XOF",
            "month": month_start.strftime("%Y-%m"),
            "year": now.year,
            "collected_month": this_month["amount"],
            "collected_prev_month": prev_collected,
            "collected_year": years[now.year]["amount"],
            "collected_all": total["amount"],
            "collected_subscriptions": total["subscriptions"],
            "collected_packs": total["packs"],
            "collected_manual": manual,
            "fees_all": fees,
            "fees_unknown": fees_unknown,
            "net_all": total["net"],
            "test_collected": sum(test_by_business.values()),
            "mrr": mrr,
            "arr": mrr * 12,
            "arpu": round(mrr / paying) if paying else 0,
            "average_collected": round(total["amount"] / ever_paid) if ever_paid else 0,
            "total_customers": len(businesses),
            "ever_paid_customers": ever_paid,
            "paying_customers": paying,
            "conversion_pct": round(ever_paid * 100 / len(businesses), 1) if businesses else 0,
            "new_customers_month": this_month["new_customers"],
            "lost_customers_month": lost_month,
            "churn_pct": round(lost_month * 100 / churn_base, 1) if churn_base else 0,
            "active_subscriptions": active,
            "active_complimentary": complimentary,
            "expired_subscriptions": expired,
            "never_subscribed": never,
            "expiring_soon": expiring_soon,
            "due_30d": due_30d,
            "unfinished_payments_30d": unfinished,
            "months": [{"date": f"{key}-01", **row} for key, row in months.items()],
            "years": [{"date": f"{year}-01-01", **years[year]} for year in sorted(years)],
            "by_plan": plan_rows,
            "customers": customers,
        }
