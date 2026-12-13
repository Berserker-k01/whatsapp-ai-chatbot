"""
WhatsApp webhook payload parser.

Converts Meta's raw, deeply-nested, type-varying webhook JSON into
the flat ParsedMessage / ParsedStatus models the rest of the app
works with. This is the only place that needs to know the specific
shape of each WhatsApp message type -- everything downstream
(event_handler, memory storage) works off the normalized result.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict

from app.whatsapp.constants import IncomingMessageType
from app.whatsapp.schemas import ParsedMessage, ParsedStatus, ParsedWebhookResult, WebhookEnvelope

logger = logging.getLogger("app.whatsapp.parser")


def _parse_timestamp(raw_timestamp: Any) -> datetime:
    """Meta sends timestamps as a Unix epoch string, e.g. "1234567890"."""
    try:
        return datetime.fromtimestamp(int(raw_timestamp), tz=timezone.utc)
    except (TypeError, ValueError):
        logger.warning("Could not parse WhatsApp timestamp %r, defaulting to now.", raw_timestamp)
        return datetime.now(tz=timezone.utc)


def parse_single_message(message: Dict[str, Any]) -> ParsedMessage:
    """
    Normalizes one entry from `value.messages[]` into a ParsedMessage,
    regardless of its type. Unknown/future types fall back to
    IncomingMessageType.UNSUPPORTED instead of raising.
    """
    raw_type = message.get("type", "")
    try:
        message_type = IncomingMessageType(raw_type)
    except ValueError:
        logger.warning("Received unsupported WhatsApp message type: %r", raw_type)
        message_type = IncomingMessageType.UNSUPPORTED

    parsed = ParsedMessage(
        message_id=message.get("id", ""),
        from_number=message.get("from", ""),
        timestamp=_parse_timestamp(message.get("timestamp")),
        message_type=message_type,
        raw=message,
    )

    if message_type == IncomingMessageType.TEXT:
        parsed.text = message.get("text", {}).get("body")

    elif message_type == IncomingMessageType.IMAGE:
        image = message.get("image", {})
        parsed.media_id = image.get("id")
        parsed.mime_type = image.get("mime_type")
        parsed.caption = image.get("caption")

    elif message_type == IncomingMessageType.AUDIO:
        audio = message.get("audio", {})
        parsed.media_id = audio.get("id")
        parsed.mime_type = audio.get("mime_type")

    elif message_type == IncomingMessageType.VIDEO:
        video = message.get("video", {})
        parsed.media_id = video.get("id")
        parsed.mime_type = video.get("mime_type")
        parsed.caption = video.get("caption")

    elif message_type == IncomingMessageType.DOCUMENT:
        document = message.get("document", {})
        parsed.media_id = document.get("id")
        parsed.mime_type = document.get("mime_type")
        parsed.caption = document.get("caption")
        parsed.filename = document.get("filename")

    elif message_type == IncomingMessageType.STICKER:
        sticker = message.get("sticker", {})
        parsed.media_id = sticker.get("id")
        parsed.mime_type = sticker.get("mime_type")

    elif message_type == IncomingMessageType.LOCATION:
        location = message.get("location", {})
        parsed.latitude = location.get("latitude")
        parsed.longitude = location.get("longitude")
        parsed.location_name = location.get("name")
        parsed.location_address = location.get("address")

    elif message_type == IncomingMessageType.CONTACTS:
        parsed.contacts_data = message.get("contacts", [])

    elif message_type == IncomingMessageType.INTERACTIVE:
        interactive = message.get("interactive", {})
        interactive_type = interactive.get("type")
        if interactive_type == "button_reply":
            reply = interactive.get("button_reply", {})
            parsed.interactive_reply_id = reply.get("id")
            parsed.interactive_reply_title = reply.get("title")
        elif interactive_type == "list_reply":
            reply = interactive.get("list_reply", {})
            parsed.interactive_reply_id = reply.get("id")
            parsed.interactive_reply_title = reply.get("title")

    elif message_type == IncomingMessageType.BUTTON:
        # Quick-reply button click on a previously sent template message.
        button = message.get("button", {})
        parsed.button_payload = button.get("payload")
        parsed.button_text = button.get("text")

    elif message_type == IncomingMessageType.REACTION:
        reaction = message.get("reaction", {})
        parsed.text = reaction.get("emoji")

    else:
        logger.info("Storing unsupported message type %r without type-specific parsing.", raw_type)

    return parsed


def parse_single_status(status: Dict[str, Any]) -> ParsedStatus:
    """Normalizes one entry from `value.statuses[]` (delivery/read receipts)."""
    return ParsedStatus(
        message_id=status.get("id", ""),
        recipient_number=status.get("recipient_id", ""),
        status=status.get("status", "unknown"),
        timestamp=_parse_timestamp(status.get("timestamp")),
        raw=status,
    )


def parse_webhook_payload(raw_payload: Dict[str, Any]) -> ParsedWebhookResult:
    """
    Parses a full webhook POST body into a ParsedWebhookResult
    containing every message and every status update found across
    all entries and changes -- a single webhook delivery can contain
    multiple of each.
    """
    envelope = WebhookEnvelope.model_validate(raw_payload)
    result = ParsedWebhookResult()

    for entry in envelope.entry:
        for change in entry.changes:
            value = change.value
            phone_number_id = (value.metadata or {}).get("phone_number_id")
            profile_names = {
                c.get("wa_id"): (c.get("profile") or {}).get("name") for c in (value.contacts or []) if isinstance(c, dict)
            }

            for raw_message in value.messages or []:
                try:
                    parsed = parse_single_message(raw_message)
                    parsed.phone_number_id = phone_number_id
                    parsed.contact_name = profile_names.get(parsed.from_number)
                    result.messages.append(parsed)
                except Exception:
                    logger.exception("Failed to parse an individual message; skipping it. raw=%r", raw_message)

            for raw_status in value.statuses or []:
                try:
                    result.statuses.append(parse_single_status(raw_status))
                except Exception:
                    logger.exception("Failed to parse an individual status; skipping it. raw=%r", raw_status)

    return result
