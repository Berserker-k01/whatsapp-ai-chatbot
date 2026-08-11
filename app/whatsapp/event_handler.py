"""
WhatsApp event handler.

Takes normalized ParsedMessage / ParsedStatus objects and decides
what to do with each one. For messages, that means: find-or-create
the sending user, find-or-create their active conversation, and
save the message into Phase 2's memory system. If AI auto-reply is
enabled (Phase 4), it then generates a reply via AIOrchestrator and
sends it back through WhatsAppSender.
"""

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.orchestrator import AIOrchestrator
from app.config.settings import get_settings
from app.core.constants import MessageRole
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService
from app.services.user_service import UserService
from app.whatsapp.constants import IncomingMessageType
from app.whatsapp.schemas import ParsedMessage, ParsedStatus
from app.whatsapp.sender import WhatsAppSender

logger = logging.getLogger("app.whatsapp.events")
settings = get_settings()


def _message_to_storable_content(message: ParsedMessage) -> str:
    """
    Converts a ParsedMessage into a single text string suitable for
    storage as a Message.content value.

    Text messages store their body verbatim. Every other type stores
    a short, descriptive placeholder referencing the media_id -- this
    keeps the memory system's `content` column simple (plain text)
    while still preserving enough information (in `raw`, logged
    separately) to fetch the actual media later if needed.
    """
    if message.message_type == IncomingMessageType.TEXT:
        return message.text or ""

    if message.message_type == IncomingMessageType.IMAGE:
        caption_part = f' caption="{message.caption}"' if message.caption else ""
        return f"[image media_id={message.media_id}{caption_part}]"

    if message.message_type == IncomingMessageType.AUDIO:
        return f"[audio media_id={message.media_id}]"

    if message.message_type == IncomingMessageType.VIDEO:
        caption_part = f' caption="{message.caption}"' if message.caption else ""
        return f"[video media_id={message.media_id}{caption_part}]"

    if message.message_type == IncomingMessageType.DOCUMENT:
        return f"[document media_id={message.media_id} filename={message.filename}]"

    if message.message_type == IncomingMessageType.STICKER:
        return f"[sticker media_id={message.media_id}]"

    if message.message_type == IncomingMessageType.LOCATION:
        return f"[location lat={message.latitude} lng={message.longitude} name={message.location_name}]"

    if message.message_type == IncomingMessageType.CONTACTS:
        return f"[contacts shared count={len(message.contacts_data or [])}]"

    if message.message_type == IncomingMessageType.INTERACTIVE:
        return f"[interactive reply id={message.interactive_reply_id} title={message.interactive_reply_title}]"

    if message.message_type == IncomingMessageType.BUTTON:
        return f"[button reply payload={message.button_payload} text={message.button_text}]"

    if message.message_type == IncomingMessageType.REACTION:
        return f"[reaction {message.text}]"

    return "[unsupported message type received]"


class WhatsAppEventHandler:
    """Processes normalized WhatsApp events (messages and statuses)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_service = UserService(session)
        self.conversation_service = ConversationService(session)
        self.memory_service = MemoryService(session)
        self.ai_orchestrator = AIOrchestrator(session)
        self.sender = WhatsAppSender()

    async def handle_message(self, message: ParsedMessage) -> None:
        """
        Persists an incoming message: ensures the sending user and
        an active conversation exist, then saves the message as a
        USER-role turn in the conversation memory. If AI auto-reply
        is enabled, also generates a reply and sends it back to the
        user over WhatsApp.
        """
        if message.message_type == IncomingMessageType.UNSUPPORTED:
            logger.warning("Handling unsupported message type safely (no crash). raw=%r", message.raw)

        user = await self.user_service.get_or_create_by_phone(phone_number=message.from_number)
        conversation = await self.conversation_service.get_or_create_active_conversation(user_id=user.id)

        content = _message_to_storable_content(message)
        await self.memory_service.save_message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=content,
        )

        logger.info(
            "Stored incoming WhatsApp message (type=%s, conversation_id=%s, from=%s)",
            message.message_type.value,
            conversation.id,
            message.from_number,
        )

        auto_reply_enabled = await self.ai_orchestrator.app_setting_service.get_effective_auto_reply_enabled()
        if not auto_reply_enabled:
            return

        try:
            reply_message = await self.ai_orchestrator.generate_and_save_reply(conversation.id)
            await self.sender.send_text(to=message.from_number, body=reply_message.content)
            logger.info("Sent AI-generated reply to %s (conversation_id=%s)", message.from_number, conversation.id)
        except Exception:
            # AI/sending failures must never take down webhook processing --
            # the incoming message is already safely stored either way.
            logger.exception("AI reply generation or sending failed for conversation_id=%s", conversation.id)

    async def handle_status(self, status: ParsedStatus) -> None:
        """
        Handles a delivery/read receipt status update.

        Phase 3 only logs these -- no AI/notification logic exists
        yet, and adding a status column to the Message model isn't
        required for basic Cloud API integration, so it's deliberately
        left for a later phase if/when it's actually needed.
        """
        logger.info(
            "WhatsApp status update: message_id=%s recipient=%s status=%s",
            status.message_id,
            status.recipient_number,
            status.status,
        )
