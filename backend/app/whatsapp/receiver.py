"""
WhatsApp webhook receiver.

Orchestrates the full incoming-webhook flow: parse the raw payload,
then hand each message/status to the event handler. This is the
one entry point app.whatsapp.webhook calls -- it doesn't know or
care about parsing details or persistence, keeping the transport
layer (the route) thin.
"""

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.whatsapp.event_handler import WhatsAppEventHandler
from app.whatsapp.payload_parser import parse_webhook_payload
from app.whatsapp.schemas import ParsedWebhookResult

logger = logging.getLogger("app.whatsapp.receiver")


class WhatsAppReceiver:
    """Top-level orchestrator for processing one webhook delivery."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.event_handler = WhatsAppEventHandler(session)

    async def process_webhook_payload(self, raw_payload: dict) -> ParsedWebhookResult:
        """
        Parses the payload and processes every message and status it
        contains. Each item is handled independently, wrapped in its
        own try/except, so one malformed or unexpected item never
        prevents the rest of the batch from being processed.
        """
        parsed = parse_webhook_payload(raw_payload)

        for message in parsed.messages:
            try:
                await self.event_handler.handle_message(message)
            except Exception:
                logger.exception("Failed to handle an incoming message (message_id=%s)", message.message_id)

        for status in parsed.statuses:
            try:
                await self.event_handler.handle_status(status)
            except Exception:
                logger.exception("Failed to handle a status update (message_id=%s)", status.message_id)

        logger.info(
            "Processed webhook delivery: %d message(s), %d status update(s).",
            len(parsed.messages),
            len(parsed.statuses),
        )
        return parsed
