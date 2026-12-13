"""
The shared Wasell number.

Every business that has not connected a WhatsApp number of its own is
reached through the platform's number (WHATSAPP_PHONE_NUMBER_ID). Each
such business has a short code; its wa.me link and QR code prefill
"#CODE", so the customer's first message says which business they want.

Routing an incoming message on the shared number:
1. "#CODE" in the text, or a pick from the menu, selects that business.
2. A lone switch word ("changer", "change"…) forgets the choice and shows the menu.
3. Otherwise the customer's last choice is used.
4. With no choice yet: a bare code selects its business; if only one business
   uses the shared number it is selected silently (single-business install);
   else the customer gets a menu of the businesses they already talked to, or
   is asked for a code. The menu never lists businesses the customer does not know.
"""

import logging
import re
import secrets
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import quote

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.models.business import Business
from app.models.shared_number import SharedNumberSession
from app.models.user import User
from app.whatsapp.constants import IncomingMessageType
from app.whatsapp.schemas import ParsedMessage
from app.whatsapp.sender import WhatsAppSender

logger = logging.getLogger("app.whatsapp.shared")
settings = get_settings()

CODE_RE = re.compile(r"^[A-Z0-9]{3,20}$")
HASH_CODE_RE = re.compile(r"#([A-Za-z0-9]{3,20})\b")
MENU_PREFIX = "biz:"
MENU_LIMIT = 10  # WhatsApp list messages hold at most 10 rows.

# A message made of only one of these words forgets the current business.
SWITCH_WORDS = {"changer", "change", "switch", "cambiar", "сменить"}

GREETING = {"fr": "Bonjour", "en": "Hello", "es": "Hola", "ru": "Здравствуйте"}

# Sent before any business is chosen, in SHARED_NUMBER_LANGUAGE.
PLATFORM_TEXT = {
    "ask_code": {
        "fr": "Bonjour ! Ce numéro WhatsApp est partagé par plusieurs entreprises. Envoyez le code de l'entreprise que vous voulez contacter (il figure sur son lien ou son QR code), par exemple #BOUTIQUE.",
        "en": "Hello! This WhatsApp number is shared by several businesses. Send the code of the business you want to reach (it is on its link or QR code), for example #SHOP.",
        "es": "¡Hola! Este número de WhatsApp lo comparten varias empresas. Envía el código de la empresa que quieres contactar (aparece en su enlace o código QR), por ejemplo #TIENDA.",
        "ru": "Здравствуйте! Этим номером WhatsApp пользуются несколько компаний. Отправьте код нужной компании (он есть в её ссылке или QR-коде), например #SHOP.",
    },
    "unknown_code": {
        "fr": "Le code #{code} ne correspond à aucune entreprise. Vérifiez-le et renvoyez-le.",
        "en": "The code #{code} does not match any business. Check it and send it again.",
        "es": "El código #{code} no corresponde a ninguna empresa. Revísalo y envíalo de nuevo.",
        "ru": "Код #{code} не подходит ни одной компании. Проверьте его и отправьте снова.",
    },
    "menu_body": {
        "fr": "Avec quelle entreprise voulez-vous parler ? Pour une autre entreprise, envoyez son code.",
        "en": "Which business do you want to talk to? For another business, send its code.",
        "es": "¿Con qué empresa quieres hablar? Para otra empresa, envía su código.",
        "ru": "С какой компанией вы хотите связаться? Для другой компании отправьте её код.",
    },
    "menu_button": {"fr": "Choisir", "en": "Choose", "es": "Elegir", "ru": "Выбрать"},
    "menu_section": {"fr": "Entreprises", "en": "Businesses", "es": "Empresas", "ru": "Компании"},
}

# Sent in the business's language when a customer starts talking to it on the shared number.
HEADER = {
    "fr": "Vous parlez avec l'assistant de *{name}*. Pour contacter une autre entreprise, écrivez « changer ».",
    "en": "You are talking to the assistant of *{name}*. To reach another business, type \"change\".",
    "es": "Estás hablando con el asistente de *{name}*. Para contactar otra empresa, escribe «cambiar».",
    "ru": "Вы общаетесь с ассистентом компании *{name}*. Чтобы связаться с другой компанией, напишите «сменить».",
}


def _lang(code: Optional[str]) -> str:
    return code if code in GREETING else "en"


def platform_text(key: str, **values) -> str:
    return PLATFORM_TEXT[key][_lang(settings.shared_number_language)].format(**values)


def header_text(business: Business) -> str:
    return HEADER[_lang(business.language)].format(name=business.name)


def normalize_code(value: Optional[str]) -> Optional[str]:
    """'#boutique ' -> 'BOUTIQUE'; None when it is not a valid code."""
    code = (value or "").strip().lstrip("#").upper()
    return code if CODE_RE.match(code) and code.lower() not in SWITCH_WORDS else None


def is_shared_number(phone_number_id: Optional[str]) -> bool:
    return not phone_number_id or phone_number_id == settings.whatsapp_phone_number_id


def shared_link(business: Business) -> Optional[str]:
    """wa.me link to the shared number, prefilled with a greeting and the business's code."""
    number = re.sub(r"\D", "", settings.whatsapp_shared_number or "")
    if business.whatsapp_mode != "shared" or not business.wa_code or not number:
        return None
    text = f"{GREETING[_lang(business.language)]} {business.name} #{business.wa_code}"
    return f"https://wa.me/{number}?text={quote(text)}"


async def generate_code(session: AsyncSession, name: str) -> str:
    """A free code derived from the name: 'Café Lumière' -> 'CAFELUMI', then CAFELUMI2, CAFELUMI3…"""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    base = re.sub(r"[^A-Z0-9]", "", ascii_name)[:8]
    if len(base) < 3:
        base = (base + "BIZ")[:3]
    if base.lower() in SWITCH_WORDS:
        base += "1"
    for n in range(1, 1000):
        candidate = base if n == 1 else f"{base}{n}"
        if await session.scalar(select(Business.id).where(Business.wa_code == candidate)) is None:
            return candidate
    return f"{base[:6]}{secrets.token_hex(3).upper()}"


@dataclass
class Route:
    business: Optional[Business]
    # True when the customer has just started talking to this business: send the identity header.
    switched: bool = False


class SharedNumberService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------ sessions
    async def attach(self, phone: str, business_id: uuid.UUID) -> bool:
        """Points the customer's next messages at this business. Returns True if that changed anything."""
        row = await self.session.scalar(select(SharedNumberSession).where(SharedNumberSession.phone_number == phone))
        now = datetime.now(timezone.utc)
        if row is None:
            self.session.add(SharedNumberSession(phone_number=phone, business_id=business_id, updated_at=now))
            await self.session.commit()
            return True
        changed = row.business_id != business_id
        row.business_id, row.updated_at = business_id, now
        await self.session.commit()
        return changed

    async def attach_if_shared(self, business: Business, phone: str) -> None:
        """A business on the shared number writes first (inbox reply, invoice, campaign): answers come back to it."""
        if business.whatsapp_mode == "shared" and phone:
            await self.attach(phone, business.id)

    async def forget(self, phone: str) -> None:
        await self.session.execute(delete(SharedNumberSession).where(SharedNumberSession.phone_number == phone))
        await self.session.commit()

    # ------------------------------------------------------------------ lookups
    async def _shared_by_code(self, code: str) -> Optional[Business]:
        return await self.session.scalar(
            select(Business).where(Business.wa_code == code, Business.whatsapp_phone_number_id.is_(None), Business.evo_instance.is_(None))
        )

    async def _known(self, phone: str) -> List[Business]:
        """Businesses on the shared number this customer already talked to, most recent first."""
        rows = await self.session.execute(
            select(Business)
            .join(User, User.business_id == Business.id)
            .where(User.phone_number == phone, Business.whatsapp_phone_number_id.is_(None), Business.evo_instance.is_(None), Business.wa_code.is_not(None))
            .order_by(User.updated_at.desc())
            .limit(MENU_LIMIT)
        )
        return list(rows.scalars().unique())

    # ------------------------------------------------------------------ routing
    async def route(self, message: ParsedMessage) -> Route:
        phone = message.from_number
        text = (message.text or message.button_text or "").strip()

        code = None
        if message.message_type == IncomingMessageType.INTERACTIVE and (message.interactive_reply_id or "").startswith(MENU_PREFIX):
            code = normalize_code(message.interactive_reply_id[len(MENU_PREFIX):])
        elif (match := HASH_CODE_RE.search(text)) is not None:
            code = match.group(1).upper()
        if code:
            business = await self._shared_by_code(code)
            if business is None:
                await self._send_text(phone, platform_text("unknown_code", code=code))
                return Route(None)
            return Route(business, await self.attach(phone, business.id))

        if text.lower().strip(" .!?") in SWITCH_WORDS:
            await self.forget(phone)
            await self._prompt(phone)
            return Route(None)

        row = await self.session.scalar(select(SharedNumberSession).where(SharedNumberSession.phone_number == phone))
        if row is not None:
            business = await self.session.get(Business, row.business_id)
            if business is not None and business.whatsapp_mode == "shared":
                return Route(business)
            await self.forget(phone)  # That business moved to a number of its own.

        bare = normalize_code(text) if " " not in text else None
        if bare and (business := await self._shared_by_code(bare)) is not None:
            await self.attach(phone, business.id)
            return Route(business, True)

        shared = (await self.session.execute(select(Business).where(Business.whatsapp_phone_number_id.is_(None), Business.evo_instance.is_(None)).limit(2))).scalars().all()
        if len(shared) == 1:
            await self.attach(phone, shared[0].id)
            return Route(shared[0])

        await self._prompt(phone)
        return Route(None)

    async def shared_count(self) -> int:
        return await self.session.scalar(select(func.count(Business.id)).where(Business.whatsapp_phone_number_id.is_(None), Business.evo_instance.is_(None))) or 0

    # ------------------------------------------------------------------ platform messages
    async def _prompt(self, phone: str) -> None:
        known = await self._known(phone)
        if not known:
            await self._send_text(phone, platform_text("ask_code"))
            return
        rows = [{"id": f"{MENU_PREFIX}{b.wa_code}", "title": b.name[:24], "description": f"#{b.wa_code}"} for b in known]
        try:
            await WhatsAppSender().send_list(
                to=phone,
                body=platform_text("menu_body"),
                button=platform_text("menu_button"),
                section_title=platform_text("menu_section"),
                rows=rows,
            )
        except Exception:
            logger.exception("Could not send the business menu to %s", phone)

    async def _send_text(self, phone: str, text: str) -> None:
        try:
            await WhatsAppSender().send_text(to=phone, body=text)
        except Exception:
            logger.exception("Could not send a shared-number message to %s", phone)
