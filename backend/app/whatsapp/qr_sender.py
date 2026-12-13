"""
Sending through a QR-linked number (Evolution API), with the safeguards that keep
the number looking like a person answering their customers rather than a bulk sender:

- only people who wrote to the business recently can be messaged (no cold outreach);
- daily cap (lower during the warm-up days after linking), hourly and per-minute caps;
- per-contact hourly cap, which also stops two bots answering each other forever;
- a pause between two sends from the same number, with random jitter;
- the customer's message is marked read after a short, human pause, then "typing…"
  shows for a time that grows with the length of the answer.

QrSender.send_text returns the same shape as the Meta sender ({"messages": [{"id": …}]}),
so callers do not care which channel a business uses.
"""

import asyncio
import logging
import random
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.constants import MessageRole
from app.core.exceptions import AppBaseException
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.whatsapp.evolution_client import EvolutionClient

logger = logging.getLogger("app.whatsapp.qr")
settings = get_settings()


class QrLimitError(AppBaseException):
    """A safeguard refused the send. `reason` is a short code: not_linked, cold_contact, daily, hourly, contact."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message=message, status_code=429, details={"reason": reason})
        self.reason = reason


# Per-number pacing lives in memory: it only has to hold within seconds and minutes.
_locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
_last_sent: Dict[str, float] = {}
_recent: Dict[str, Deque[float]] = defaultdict(deque)


def typing_ms(text: str) -> int:
    """About how long a person takes to type the answer, between 1.5 and 8 seconds, never twice the same."""
    base = 600 + 35 * len(text or "")
    return int(min(max(base, 1500), 8000) + random.randint(0, 900))


def daily_limit(business: Business) -> int:
    started = business.evo_connected_at
    if started is not None and started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if started is None or datetime.now(timezone.utc) - started < timedelta(days=settings.qr_warmup_days):
        return settings.qr_daily_limit_warmup
    return settings.qr_daily_limit


async def sent_since(session: AsyncSession, business_id, since: datetime, phone: Optional[str] = None) -> int:
    query = (
        select(func.count(Message.id))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.business_id == business_id, Message.role == MessageRole.ASSISTANT, Message.created_at >= since)
    )
    if phone is not None:
        query = query.join(User, User.id == Conversation.user_id).where(User.phone_number == phone)
    return await session.scalar(query) or 0


async def wrote_recently(session: AsyncSession, business_id, phone: str) -> bool:
    since = datetime.now(timezone.utc) - timedelta(hours=settings.qr_contact_window_hours)
    found = await session.scalar(
        select(Message.id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(User, User.id == Conversation.user_id)
        .where(
            Conversation.business_id == business_id,
            User.phone_number == phone,
            Message.role == MessageRole.USER,
            Message.created_at >= since,
        )
        .limit(1)
    )
    return found is not None


async def usage(session: AsyncSession, business: Business) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    return {
        "sent_24h": await sent_since(session, business.id, now - timedelta(days=1)),
        "daily_limit": daily_limit(business),
        "sent_1h": await sent_since(session, business.id, now - timedelta(hours=1)),
        "hourly_limit": settings.qr_hourly_limit,
        "warmup": daily_limit(business) == settings.qr_daily_limit_warmup,
    }


class QrSender:
    def __init__(self, session: AsyncSession, business: Business) -> None:
        self.session = session
        self.business_id = business.id
        self.business = business
        self.instance = business.evo_instance or ""
        # Recipient already checked by the caller (the AI path checks before generating a reply).
        self._checked_for: Optional[str] = None

    async def check(self, to: str) -> None:
        """Raises QrLimitError when a safeguard forbids messaging `to` now (counts exclude the message about to go)."""
        if not self.instance or self.business.evo_state != "open":
            raise QrLimitError("not_linked", "The WhatsApp number linked by QR code is not connected.")
        if not await wrote_recently(self.session, self.business_id, to):
            raise QrLimitError(
                "cold_contact",
                f"On a number linked by QR code you can only message customers who wrote to you in the last {settings.qr_contact_window_hours} hours.",
            )
        now = datetime.now(timezone.utc)
        if await sent_since(self.session, self.business_id, now - timedelta(days=1)) >= daily_limit(self.business):
            raise QrLimitError("daily", "Daily sending limit of the number linked by QR code reached.")
        if await sent_since(self.session, self.business_id, now - timedelta(hours=1)) >= settings.qr_hourly_limit:
            raise QrLimitError("hourly", "Hourly sending limit of the number linked by QR code reached.")
        if await sent_since(self.session, self.business_id, now - timedelta(hours=1), phone=to) >= settings.qr_per_contact_hourly_limit:
            raise QrLimitError("contact", "Too many messages to this customer in the last hour.")
        self._checked_for = to

    async def before_reply(self, raw: Dict[str, Any]) -> None:
        """Marks the customer's message read after a short human pause (best effort)."""
        key = (raw or {}).get("key") or {}
        if not key.get("remoteJid") or not key.get("id"):
            return
        await asyncio.sleep(random.uniform(1.0, 3.0))
        try:
            await EvolutionClient().mark_read(self.instance, key["remoteJid"], key["id"])
        except Exception:
            logger.info("Could not mark message %s read on %s", key.get("id"), self.instance)

    async def send_text(self, to: str, body: str, preview_url: bool = False) -> Dict[str, Any]:
        if self._checked_for != to:
            await self.check(to)
        async with _locks[self.instance]:
            # Per-minute cap: wait for the oldest send of the last minute to age out (at most a minute).
            recent = _recent[self.instance]
            now = time.monotonic()
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) >= settings.qr_per_minute_limit:
                await asyncio.sleep(60 - (now - recent[0]) + random.uniform(0.5, 2.0))
            # Gap between two messages of the same number.
            gap = settings.qr_min_gap_seconds + random.uniform(0, settings.qr_gap_jitter_seconds)
            wait = _last_sent.get(self.instance, 0) + gap - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            result = await EvolutionClient().send_text(self.instance, to, body, typing_ms=typing_ms(body))
            _last_sent[self.instance] = time.monotonic()
            recent.append(_last_sent[self.instance])
        message_id = EvolutionClient.message_id(result)
        logger.info("QR send ok (instance=%s, id=%s)", self.instance, message_id)
        return {"messages": [{"id": message_id}]}
