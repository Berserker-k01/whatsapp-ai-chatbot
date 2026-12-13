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

from sqlalchemy import select

from app.ai.orchestrator import AIOrchestrator, handoff_message, matched_handoff_keyword
from app.config.settings import get_settings
from app.core.constants import CreditReason, MessageRole
from app.models.marketing import CampaignRecipient
from app.services.ai_agent_service import AIAgentService
from app.services.app_setting_service import AppSettingService
from app.services.business_service import BusinessService
from app.services.conversation_service import ConversationService
from app.services.credit_service import CreditService
from app.services.memory_service import MemoryService
from app.services.shared_number_service import SharedNumberService, header_text, is_shared_number
from app.services.user_service import UserService
from app.whatsapp.constants import IncomingMessageType
from app.whatsapp.schemas import ParsedMessage, ParsedStatus
from app.whatsapp.channel import sender_for
from app.whatsapp.qr_sender import QrLimitError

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
    """Processes normalized WhatsApp events (messages and statuses) for the business they belong to."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.business_service = BusinessService(session)
        self.user_service = UserService(session)
        self.conversation_service = ConversationService(session)
        self.memory_service = MemoryService(session)
        self.credit_service = CreditService(session)

    async def handle_message(self, message: ParsedMessage, business=None, answer: bool = True) -> None:
        """
        Stores an incoming message in the right business, then, if that
        business has auto-reply on, is active and has credits, sends an
        AI reply (charging ai_reply_credit_cost credits).

        `business` is given when the channel already knows it (number linked by QR code);
        answer=False stores the message without replying (old history, or a burst being merged).
        """
        # Meta re-delivers webhooks it thinks failed: never store or answer the same message twice.
        if message.message_id and await self.memory_service.is_duplicate(message.message_id):
            logger.info("Duplicate WhatsApp delivery ignored (message_id=%s)", message.message_id)
            return

        switched = False
        if business is None:
            business = await self.business_service.resolve_for_phone_number_id(message.phone_number_id)
            if business is None and is_shared_number(message.phone_number_id):
                # The shared Wasell number: the customer's code or last choice says which business this is for.
                route = await SharedNumberService(self.session).route(message)
                if route.business is None:
                    logger.info("Shared number: no business chosen yet by %s; prompt sent.", message.from_number)
                    return
                business, switched = route.business, route.switched
        if business is None:
            logger.warning("No business is connected to WhatsApp phone_number_id=%s; message dropped.", message.phone_number_id)
            return
        await self._store_and_reply(message, business, switched, answer)

    async def _store_and_reply(self, message: ParsedMessage, business, switched: bool, answer: bool) -> None:
        if message.message_type == IncomingMessageType.UNSUPPORTED:
            logger.warning("Handling unsupported message type safely (no crash). raw=%r", message.raw)

        user = await self.user_service.get_or_create_by_phone(business.id, message.from_number, name=message.contact_name)
        conversation = await self.conversation_service.get_or_create_active_conversation(business.id, user.id)
        await self.memory_service.save_message(
            conversation_id=conversation.id,
            role=MessageRole.USER,
            content=_message_to_storable_content(message),
            external_id=message.message_id or None,
        )
        logger.info(
            "Stored incoming WhatsApp message (business=%s, type=%s, conversation_id=%s)",
            business.id,
            message.message_type.value,
            conversation.id,
        )

        # A closed conversation reopens when the customer writes again.
        if conversation.mode == "closed":
            conversation.mode = "ai"
            conversation.handoff_reason = None
            await self.session.commit()
        if not answer:
            return
        if conversation.mode == "human":
            logger.info("Conversation %s is handled by a human; no AI reply.", conversation.id)
            return
        if not business.is_active:
            logger.info("Business %s is suspended; no AI reply.", business.id)
            return
        if not await AppSettingService(self.session, business.id).get_effective_auto_reply_enabled():
            return

        # Plain values: a rollback below expires ORM objects, and reading them afterwards would fail.
        business_id, conversation_id, language = business.id, conversation.id, business.language
        sender = sender_for(self.session, business)

        if hasattr(sender, "check"):
            # Number linked by QR code: check the sending limits before spending anything on a reply.
            try:
                await sender.check(message.from_number)
            except QrLimitError as exc:
                logger.warning("QR safeguard: no AI reply (business=%s, reason=%s)", business_id, exc.reason)
                await self.conversation_service.hand_off(conversation, f"Sending limit of the QR-linked number ({exc.reason})")
                return

        if switched:
            # On the shared number, say clearly which business is answering.
            text = header_text(business)
            try:
                result = await sender.send_text(to=message.from_number, body=text)
                wamid = ((result or {}).get("messages") or [{}])[0].get("id")
                await self.memory_service.save_message(conversation_id, MessageRole.ASSISTANT, text, external_id=wamid)
            except Exception:
                logger.exception("Could not send the shared-number header for conversation_id=%s", conversation_id)

        # Handoff keywords of the answering agent: straight to a human, no AI call, no credit.
        agent = await AIAgentService(self.session, business_id).for_conversation(conversation)
        keyword = matched_handoff_keyword(agent, message.text or "")
        if keyword:
            await self.conversation_service.hand_off(conversation, f'Keyword "{keyword}"')
            text = handoff_message(language)
            try:
                result = await sender.send_text(to=message.from_number, body=text)
                wamid = ((result or {}).get("messages") or [{}])[0].get("id")
                await self.memory_service.save_message(conversation_id, MessageRole.ASSISTANT, text, external_id=wamid)
            except Exception:
                logger.exception("Could not send the handoff notice for conversation_id=%s", conversation_id)
            return

        cost = settings.ai_reply_credit_cost
        if not await self.credit_service.try_consume(business_id, cost, CreditReason.AI_REPLY.value):
            logger.warning("Business %s has no credits left; no AI reply.", business_id)
            return

        orchestrator = AIOrchestrator(self.session, business_id)
        try:
            if hasattr(sender, "before_reply"):
                await sender.before_reply(message.raw)  # QR-linked number: read receipt after a human pause.
            reply = await orchestrator.generate_and_save_reply(conversation_id)
            result = await sender.send_text(to=message.from_number, body=reply.text)
            logger.info("Sent AI-generated reply (business=%s, conversation_id=%s)", business_id, conversation_id)
        except QrLimitError as exc:
            # A safeguard of the QR-linked number stopped the reply: the team takes the conversation.
            logger.warning("QR safeguard stopped the AI reply (business=%s): %s", business_id, exc.reason)
            await self.session.rollback()
            await self.credit_service.refund(business_id, cost, CreditReason.ADJUSTMENT.value, note="Refund: sending limit reached")
            conversation = await self.conversation_service.get_conversation(conversation_id)
            if conversation is not None:
                await self.conversation_service.hand_off(conversation, f"Sending limit of the QR-linked number ({exc.reason})")
            return
        except Exception:
            # The customer got nothing, so the credit is given back. Webhook processing carries on.
            logger.exception("AI reply generation or sending failed for conversation_id=%s", conversation_id)
            await self.session.rollback()
            await self.credit_service.refund(business_id, cost, CreditReason.ADJUSTMENT.value, note="Refund: AI reply failed")
            return

        wamid = ((result or {}).get("messages") or [{}])[0].get("id")
        if wamid and reply.message is not None:
            reply.message.external_id = wamid
            await self.session.commit()
        if reply.handoff:
            conversation = await self.conversation_service.get_conversation(conversation_id)
            await self.conversation_service.hand_off(conversation, "The AI asked for a human")

        # Long-term memory is best effort: a failed summary never affects the reply.
        try:
            await orchestrator.maybe_summarize(conversation_id)
        except Exception:
            logger.exception("Summarizing conversation_id=%s failed", conversation_id)
            await self.session.rollback()

    async def handle_status(self, status: ParsedStatus) -> None:
        """Delivery/read receipts: updates the campaign recipient the message was sent to, if any."""
        logger.info("WhatsApp status: message_id=%s status=%s", status.message_id, status.status)
        if not status.message_id:
            return
        recipient = await self.session.scalar(
            select(CampaignRecipient).where(CampaignRecipient.wamid == status.message_id).limit(1)
        )
        if recipient is None:
            return
        # Statuses can arrive out of order: never move backwards (read -> delivered).
        rank = {"pending": 0, "sent": 1, "delivered": 2, "read": 3}
        new = status.status
        if new == "failed":
            recipient.status = "failed"
            errors = (status.raw or {}).get("errors") or [{}]
            recipient.error = (errors[0].get("title") or errors[0].get("message") or "Delivery failed")[:255]
        elif new in rank and rank[new] > rank.get(recipient.status, 0):
            recipient.status = new
        await self.session.commit()
