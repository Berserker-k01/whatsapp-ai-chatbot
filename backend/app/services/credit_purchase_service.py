"""
Buying credits online with Tchin.

The pack and its price come from the server (CREDIT_PACKS), never from the browser. Credits are
granted once per payment, in the same transaction that marks it completed, and only when Tchin
confirms it: through the signed webhook, or through the status endpoint when the dashboard asks
(after the payment sheet closes, or when no public webhook address exists, as in development).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, List, Mapping, Optional

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.constants import CreditReason
from app.core.exceptions import BadRequestException, NotFoundException, ServiceUnavailableException
from app.models.business import Business
from app.models.credit_purchase import CreditPurchase
from app.models.plan import Plan
from app.payments.tchin import MAX_AMOUNT, MIN_AMOUNT, TchinClient, TchinError, tchin_enabled, tchin_env
from app.services.credit_service import CreditService
from app.services.subscription_service import SubscriptionService, subscription_state

logger = logging.getLogger("app.payments")

FINAL_STATUSES = {"completed", "cancelled"}
KNOWN_STATUSES = {"pending", "completed", "failed", "cancelled"}


@dataclass(frozen=True)
class CreditPack:
    id: str
    credits: int
    amount: int  # F CFA (XOF)


def credit_packs() -> List[CreditPack]:
    """Packs from CREDIT_PACKS ("credits:price,…"), skipping malformed ones and prices Tchin refuses."""
    packs: List[CreditPack] = []
    for chunk in get_settings().credit_packs.split(","):
        credits_text, _, amount_text = chunk.strip().partition(":")
        try:
            credits, amount = int(credits_text), int(amount_text)
        except ValueError:
            continue
        if credits <= 0 or not MIN_AMOUNT <= amount <= MAX_AMOUNT:
            logger.warning("Credit pack %r ignored: credits must be > 0 and the price between %s and %s F CFA.", chunk, MIN_AMOUNT, MAX_AMOUNT)
            continue
        packs.append(CreditPack(id=f"c{credits}", credits=credits, amount=amount))
    return sorted(packs, key=lambda p: p.credits)


def purchases_enabled() -> bool:
    return tchin_enabled() and bool(credit_packs())


def _https(url: str) -> Optional[str]:
    url = url.strip().rstrip("/")
    return url if url.startswith("https://") else None


def _fees_on_customer() -> Optional[bool]:
    payer = get_settings().tchin_fees_payer.strip().lower()
    return True if payer == "customer" else False if payer == "business" else None


def _int(value: Any) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


class CreditPurchaseService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def start(self, business: Business, account_id: Optional[uuid.UUID], pack_id: str) -> tuple[CreditPurchase, str]:
        """Creates the Tchin payment for a pack of extra credits (subscribers only)."""
        pack = next((p for p in credit_packs() if p.id == pack_id), None)
        if pack is None:
            raise BadRequestException(message="Unknown credit pack.")
        if subscription_state(business, None).status != "active":
            raise BadRequestException(message="Subscribe first: extra credits are for active subscriptions.")
        return await self._create(business, account_id, "pack", pack.credits, pack.amount, None, f"Wasell - {pack.credits} credits")

    async def start_subscription(self, business: Business, account_id: Optional[uuid.UUID], plan_id: uuid.UUID) -> tuple[CreditPurchase, str]:
        """Creates the Tchin payment for one period of a plan (new subscription, renewal or change)."""
        plan = await self.session.get(Plan, plan_id)
        if plan is None or not plan.is_active:
            raise BadRequestException(message="This plan is not available.")
        if not MIN_AMOUNT <= plan.price <= MAX_AMOUNT:
            raise BadRequestException(message="This plan cannot be bought online.")
        return await self._create(business, account_id, "subscription", plan.credits, plan.price, plan.id, f"Wasell - {plan.name} ({plan.period_days} days)")

    async def _create(
        self, business: Business, account_id: Optional[uuid.UUID], kind: str, credits: int, amount: int, plan_id: Optional[uuid.UUID], description: str
    ) -> tuple[CreditPurchase, str]:
        """Records the purchase, then asks Tchin for the payment. Returns it and Tchin's payment page URL."""
        if not tchin_enabled():
            raise ServiceUnavailableException(message="Online payment is not configured.")
        purchase = CreditPurchase(
            business_id=business.id, account_id=account_id, kind=kind, plan_id=plan_id, credits=credits, amount=amount, env=tchin_env(), status="pending"
        )
        self.session.add(purchase)
        await self.session.flush()

        settings = get_settings()
        api_url, app_url = _https(settings.public_api_url), _https(settings.public_app_url)
        back = f"{app_url}/billing?purchase={purchase.id}" if app_url else None
        try:
            data = await TchinClient().create_payment(
                amount=amount,
                description=description,
                callback_url=f"{api_url}/webhook/tchin" if api_url else None,
                return_url=back,
                cancel_url=back,
                fees_on_customer=_fees_on_customer(),
            )
        except TchinError:
            await self.session.rollback()
            raise
        token = str(data.get("token") or "").strip()
        if not token:
            await self.session.rollback()
            raise TchinError(message="The payment service did not return a payment.")
        purchase.token = token
        await self.session.commit()
        logger.info("Purchase %s started (%s): %s credits for %s XOF (%s).", purchase.id, kind, credits, amount, purchase.env)
        return purchase, str(data.get("payment_url") or f"https://tchin.tech/pay/{token}")

    def add_manual(self, business: Business, plan: Plan, periods: int, amount: int, account_id: Optional[uuid.UUID]) -> CreditPurchase:
        """Adds a payment received outside Tchin (cash, transfer) to the session; the caller commits."""
        purchase = CreditPurchase(
            business_id=business.id,
            account_id=account_id,
            provider="manual",
            kind="subscription",
            plan_id=plan.id,
            credits=plan.credits * periods,
            amount=amount,
            paid_amount=amount,
            fee=0,
            net=amount,
            env="live",
            status="completed",
            method="manual",
            completed_at=datetime.now(timezone.utc),
        )
        self.session.add(purchase)
        return purchase

    async def void_manual(self, purchase_id: uuid.UUID) -> None:
        purchase = await self.session.get(CreditPurchase, purchase_id)
        if purchase is None:
            raise NotFoundException(message="Payment not found.")
        if purchase.provider != "manual":
            raise BadRequestException(message="Only payments recorded by the admin can be voided.")
        purchase.status = "cancelled"
        await self.session.commit()

    async def get(self, business_id: uuid.UUID, purchase_id: uuid.UUID) -> CreditPurchase:
        purchase = await self.session.get(CreditPurchase, purchase_id)
        if purchase is None or purchase.business_id != business_id:
            raise NotFoundException(message="Purchase not found.")
        return purchase

    async def recent(self, business_id: uuid.UUID, limit: int = 20) -> List[CreditPurchase]:
        rows = await self.session.execute(
            select(CreditPurchase)
            .where(
                CreditPurchase.business_id == business_id,
                or_(CreditPurchase.token.is_not(None), CreditPurchase.provider == "manual"),
            )
            .order_by(CreditPurchase.created_at.desc())
            .limit(limit)
        )
        return list(rows.scalars().all())

    async def refresh(self, purchase: CreditPurchase) -> CreditPurchase:
        """Asks Tchin for the payment's status (the source of truth) and applies it."""
        if purchase.status in FINAL_STATUSES or not purchase.token:
            return purchase
        data = await TchinClient().status(purchase.token)
        amount = _int(data.get("amount"))
        if amount is not None and amount != purchase.amount:
            logger.error("Purchase %s: Tchin reports %s XOF, %s expected. Not credited.", purchase.id, amount, purchase.amount)
            return purchase
        await self._apply(purchase, status=str(data.get("status", "")), mode=str(data.get("env", "")), method=data.get("method"))
        return purchase

    async def handle_webhook(self, fields: Mapping[str, Any]) -> None:
        """A verified Tchin webhook. Only payments (no "kind") concern credits."""
        if fields.get("kind"):
            return
        reference = str(fields.get("reference") or "").strip()
        if not reference:
            return
        row = await self.session.execute(select(CreditPurchase).where(CreditPurchase.token == reference))
        purchase = row.scalar_one_or_none()
        if purchase is None:
            logger.warning("Tchin webhook for an unknown payment %s ignored.", reference)
            return
        await self._apply(
            purchase,
            status=str(fields.get("status", "")),
            mode=str(fields.get("mode", "")),
            method=fields.get("method"),
            paid_amount=_int(fields.get("amount")),
            fee=_int(fields.get("fee")),
            net=_int(fields.get("net")),
            fail_reason=str(fields.get("fail_reason") or "") or None,
        )

    async def _apply(
        self,
        purchase: CreditPurchase,
        status: str,
        mode: str,
        method: Any = None,
        paid_amount: Optional[int] = None,
        fee: Optional[int] = None,
        net: Optional[int] = None,
        fail_reason: Optional[str] = None,
    ) -> None:
        status = status.strip().lower()
        if status not in KNOWN_STATUSES or purchase.status == "completed":
            return
        details = {k: v for k, v in (("method", method and str(method)[:40]), ("paid_amount", paid_amount), ("fee", fee), ("net", net)) if v is not None}

        if status == "completed":
            # A test payment never buys credits on a live platform (and the reverse).
            if mode.strip().lower() != purchase.env:
                logger.error("Purchase %s paid in mode %r, %r expected. Not credited.", purchase.id, mode, purchase.env)
                return
            # Marks it completed only if nobody did yet: the webhook and a status check can race.
            result = await self.session.execute(
                update(CreditPurchase)
                .where(CreditPurchase.id == purchase.id, CreditPurchase.status != "completed")
                .values(status="completed", completed_at=datetime.now(timezone.utc), fail_reason=None, **details)
                .returning(CreditPurchase.id)
            )
            if result.scalar_one_or_none() is None:
                await self.session.rollback()
                await self.session.refresh(purchase)
                return
            # Commits the purchase and what it buys together.
            await self._fulfil(purchase)
            await self.session.refresh(purchase)
            logger.info("Purchase %s (%s) completed: %s credits granted.", purchase.id, purchase.kind, purchase.credits)
            return

        values: dict = {"status": status, **details}
        if fail_reason is not None:
            values["fail_reason"] = fail_reason[:255]
        await self.session.execute(
            update(CreditPurchase).where(CreditPurchase.id == purchase.id, CreditPurchase.status != "completed").values(**values)
        )
        await self.session.commit()
        await self.session.refresh(purchase)

    async def _fulfil(self, purchase: CreditPurchase) -> None:
        """Grants what was paid for, in the transaction that marked the purchase completed."""
        note = f"Tchin {purchase.token}"
        if purchase.kind == "subscription":
            plan = await self.session.get(Plan, purchase.plan_id) if purchase.plan_id else None
            business = await self.session.get(Business, purchase.business_id)
            if plan is not None and business is not None:
                await SubscriptionService(self.session).activate(business, plan, 1, account_id=purchase.account_id, note=f"{plan.name} - {note}")
                return
            # The plan vanished after payment: the credits are kept as extra credits, nothing is lost.
            logger.error("Purchase %s: plan %s not found; credits granted as extra credits.", purchase.id, purchase.plan_id)
        await CreditService(self.session).adjust(purchase.business_id, purchase.credits, CreditReason.PURCHASE.value, note=note, account_id=purchase.account_id)
