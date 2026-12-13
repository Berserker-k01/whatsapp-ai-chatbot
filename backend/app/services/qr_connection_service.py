"""
Linking a business's own WhatsApp by QR code (Evolution API), and the events Evolution sends back.

Lifecycle: start (risks accepted) -> QR shown -> phone scans -> state "open" -> messages flow.
State is kept in sync both from Evolution's webhook and from the dashboard's polling, so it
stays right even when the webhook cannot reach this server.
"""

import asyncio
import logging
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Set

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.exceptions import BadRequestException, ConflictException
from app.db.session import AsyncSessionLocal
from app.models.business import Business
from app.whatsapp.constants import IncomingMessageType
from app.whatsapp.evolution_client import EvolutionClient, EvolutionError, jid_to_number, owner_number, qr_payload, webhook_events
from app.whatsapp.schemas import ParsedMessage

logger = logging.getLogger("app.whatsapp.qr")
settings = get_settings()

# Message kinds Evolution reports that are not something a customer said: never stored, never answered.
_IGNORED_TYPES = {"protocolMessage", "reactionMessage", "pollUpdateMessage", "senderKeyDistributionMessage", "messageContextInfo", "ephemeralMessage"}
# Background tasks must be referenced until they finish.
_tasks: Set[asyncio.Task] = set()
# Messages received per (business, customer) while waiting to answer a burst.
_bursts: Dict[tuple, int] = defaultdict(int)
BURST_SECONDS = 4.0


def webhook_url(business: Business) -> str:
    base = settings.evolution_webhook_base_url.rstrip("/")
    return f"{base}/webhook/evolution/{business.evo_instance}?token={business.evo_token}"


class QrConnectionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def start(self, business: Business, accept_risks: bool) -> Dict[str, Any]:
        if not accept_risks:
            raise BadRequestException(message="Please confirm you understand the risks of the QR code connection.")
        if business.whatsapp_phone_number_id:
            raise ConflictException(message="This business already answers on a number connected through Meta. Disconnect it first.")
        client = EvolutionClient()
        if not business.evo_instance:
            business.evo_instance = f"wasell-{business.id.hex[:12]}"
            business.evo_token = secrets.token_urlsafe(32)[:48]
            business.evo_state = "connecting"
            business.evo_risk_accepted_at = datetime.now(timezone.utc)
            await self.session.commit()
            try:
                created = await client.create_instance(business.evo_instance, webhook_url(business))
            except EvolutionError:
                business.evo_instance = business.evo_token = business.evo_state = None
                await self.session.commit()
                raise
            return {"state": "connecting", **qr_payload(created)}
        return await self.code(business)

    async def code(self, business: Business) -> Dict[str, Any]:
        """Current state, plus a fresh QR code while the phone is not linked yet."""
        if not business.evo_instance:
            return {"state": None, "qr": None, "pairing_code": None}
        client = EvolutionClient()
        state = await self.refresh(business)
        if state == "open":
            return {"state": "open", "qr": None, "pairing_code": None}
        if state is None:
            # Removed on the gateway side (or lost): create it again.
            created = await client.create_instance(business.evo_instance, webhook_url(business))
            return {"state": "connecting", **qr_payload(created)}
        return {"state": state, **qr_payload(await client.connect(business.evo_instance))}

    async def refresh(self, business: Business) -> Optional[str]:
        """Reads the live state from Evolution and stores it (and the linked number once open)."""
        state = await EvolutionClient().state(business.evo_instance)
        await self.apply_state(business, state)
        return state

    async def apply_state(self, business: Business, state: Optional[str], reason: Optional[int] = None) -> None:
        if state == "close" and reason == 401:
            state = "logged_out"  # The phone removed the linked device (or WhatsApp did).
        changed = business.evo_state != state
        business.evo_state = state
        if state == "open":
            if business.evo_connected_at is None:
                business.evo_connected_at = datetime.now(timezone.utc)
            if not business.evo_number:
                try:
                    business.evo_number = owner_number(await EvolutionClient().info(business.evo_instance))
                except EvolutionError:
                    pass
        if changed:
            logger.info("QR link of business %s is now %s", business.id, state)
        await self.session.commit()

    async def disconnect(self, business: Business) -> Business:
        if business.evo_instance:
            client = EvolutionClient()
            for step in (client.logout, client.delete):
                try:
                    await step(business.evo_instance)
                except EvolutionError:
                    logger.info("Evolution %s failed for %s (ignored)", step.__name__, business.evo_instance)
        business.evo_instance = business.evo_token = business.evo_state = business.evo_number = None
        business.evo_connected_at = None
        if not business.wa_code:
            from app.services.shared_number_service import generate_code

            business.wa_code = await generate_code(self.session, business.name)
        await self.session.commit()
        await self.session.refresh(business)
        return business


# ---------------------------------------------------------------- incoming events

def parse_message(data: Dict[str, Any]) -> Optional[ParsedMessage]:
    """Turns one Evolution 'messages.upsert' item into the shape the event handler knows. None = ignore it."""
    key = data.get("key") or {}
    remote = key.get("remoteJid") or ""
    if key.get("fromMe") or not remote or remote.endswith("@g.us") or remote.endswith("@broadcast") or remote.endswith("@newsletter"):
        return None
    kind = data.get("messageType") or ""
    if kind in _IGNORED_TYPES:
        return None
    # Newer WhatsApp accounts address people by "lid"; the phone number then comes separately.
    phone_jid = remote
    if remote.endswith("@lid"):
        phone_jid = key.get("senderPn") or key.get("remoteJidAlt") or ""
        if not phone_jid:
            logger.warning("QR message without a phone number (lid only); ignored.")
            return None
    number = jid_to_number(phone_jid)
    if not number.isdigit():
        return None

    body = data.get("message") or {}
    text = body.get("conversation") or (body.get("extendedTextMessage") or {}).get("text")
    message_type, extra = IncomingMessageType.TEXT, {}
    if not text:
        if "imageMessage" in body:
            message_type, extra = IncomingMessageType.IMAGE, {"caption": body["imageMessage"].get("caption")}
        elif "videoMessage" in body:
            message_type, extra = IncomingMessageType.VIDEO, {"caption": body["videoMessage"].get("caption")}
        elif "audioMessage" in body:
            message_type = IncomingMessageType.AUDIO
        elif "documentMessage" in body:
            message_type, extra = IncomingMessageType.DOCUMENT, {"filename": body["documentMessage"].get("fileName")}
        elif "stickerMessage" in body:
            message_type = IncomingMessageType.STICKER
        elif "locationMessage" in body:
            loc = body["locationMessage"]
            message_type = IncomingMessageType.LOCATION
            extra = {"latitude": loc.get("degreesLatitude"), "longitude": loc.get("degreesLongitude"), "location_name": loc.get("name")}
        elif "contactMessage" in body or "contactsArrayMessage" in body:
            message_type = IncomingMessageType.CONTACTS
        else:
            message_type = IncomingMessageType.UNSUPPORTED

    stamp = data.get("messageTimestamp")
    try:
        when = datetime.fromtimestamp(int(stamp), tz=timezone.utc)
    except (TypeError, ValueError):
        when = datetime.now(timezone.utc)
    return ParsedMessage(
        message_id=key.get("id") or "",
        from_number=number,
        timestamp=when,
        contact_name=data.get("pushName") or None,
        message_type=message_type,
        text=text,
        raw={"key": {"remoteJid": remote, "id": key.get("id")}},
        **extra,
    )


def is_fresh(message: ParsedMessage) -> bool:
    """History pushed when the phone links must never be answered."""
    return datetime.now(timezone.utc) - message.timestamp <= timedelta(seconds=settings.qr_max_message_age_seconds)


async def handle_event(business_id, payload: Dict[str, Any]) -> None:
    """Processes one Evolution webhook delivery in its own session (called in the background)."""
    event = (payload.get("event") or "").lower().replace("_", ".")
    if event == "connection.update":
        data = payload.get("data") or {}
        async with AsyncSessionLocal() as session:
            business = await session.get(Business, business_id)
            if business is not None and business.evo_instance:
                await QrConnectionService(session).apply_state(business, data.get("state"), data.get("statusReason"))
        return
    if event != "messages.upsert":
        return
    for item in webhook_events(payload):
        message = parse_message(item)
        if message is not None:
            await _handle_message(business_id, message)


async def _handle_message(business_id, message: ParsedMessage) -> None:
    from app.whatsapp.event_handler import WhatsAppEventHandler

    # A customer often sends several short messages in a row: wait a moment and answer only the last one
    # (the AI reads the whole conversation, so nothing is lost), like a person would.
    burst_key = (business_id, message.from_number)
    _bursts[burst_key] += 1
    mine = _bursts[burst_key]
    await asyncio.sleep(BURST_SECONDS)
    latest = _bursts[burst_key] == mine
    if latest:
        _bursts.pop(burst_key, None)

    async with AsyncSessionLocal() as session:
        business = await session.get(Business, business_id)
        if business is None or not business.evo_instance:
            return
        try:
            await WhatsAppEventHandler(session).handle_message(message, business=business, answer=latest and is_fresh(message))
        except Exception:
            logger.exception("QR message processing failed (business=%s)", business_id)
            await session.rollback()


def schedule(business_id, payload: Dict[str, Any]) -> None:
    task = asyncio.create_task(handle_event(business_id, payload))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def find_business(session: AsyncSession, instance: str) -> Optional[Business]:
    return await session.scalar(select(Business).where(Business.evo_instance == instance))
