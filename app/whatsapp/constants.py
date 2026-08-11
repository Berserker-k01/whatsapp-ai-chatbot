"""
WhatsApp-specific enums and constants.
"""

import enum


class IncomingMessageType(str, enum.Enum):
    """
    The `type` field Meta sends on each object in `messages[]`.

    UNSUPPORTED covers any type Meta adds in the future that this
    codebase doesn't explicitly handle yet -- so new message types
    never crash the webhook, they just get logged and skipped.
    """

    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    STICKER = "sticker"
    LOCATION = "location"
    CONTACTS = "contacts"
    INTERACTIVE = "interactive"
    BUTTON = "button"
    REACTION = "reaction"
    UNSUPPORTED = "unsupported"


class WebhookChangeField(str, enum.Enum):
    """The `field` value on each entry in a webhook's `changes[]` array."""

    MESSAGES = "messages"
    OTHER = "other"


class MessageDirection(str, enum.Enum):
    """Whether a message flowed into or out of this system."""

    INBOUND = "inbound"
    OUTBOUND = "outbound"


# Header Meta signs incoming webhook payloads with.
META_SIGNATURE_HEADER = "X-Hub-Signature-256"

# Query parameter names Meta uses during GET webhook verification.
# These use dotted names (hub.mode, etc.), which is why they're
# handled as raw query params rather than normal FastAPI parameters.
HUB_MODE_PARAM = "hub.mode"
HUB_VERIFY_TOKEN_PARAM = "hub.verify_token"
HUB_CHALLENGE_PARAM = "hub.challenge"
HUB_MODE_SUBSCRIBE = "subscribe"
