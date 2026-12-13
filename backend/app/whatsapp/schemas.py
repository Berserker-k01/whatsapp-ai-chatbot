"""
WhatsApp Cloud API schemas.

Two layers of models live here:

1. Raw envelope models (WebhookEnvelope, WebhookEntry, WebhookChange,
   WebhookValue) -- these mirror Meta's actual webhook JSON shape
   just enough to route to the right handler. Individual message/
   status objects are kept as loosely-typed dicts here, because
   Meta's message shape varies significantly by type (text vs.
   image vs. location, etc.) -- app.whatsapp.payload_parser does
   the detailed, type-specific extraction.

2. Normalized internal models (ParsedMessage, ParsedStatus) -- clean,
   flat representations the rest of the app works with, regardless
   of which raw WhatsApp message type produced them.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.whatsapp.constants import IncomingMessageType


# ---------------------------------------------------------------------------
# Raw Meta webhook envelope
# ---------------------------------------------------------------------------


class WebhookValue(BaseModel):
    """The `value` object inside a webhook change -- holds messages and/or statuses."""

    model_config = ConfigDict(extra="allow")

    messaging_product: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    contacts: Optional[List[Dict[str, Any]]] = None
    messages: Optional[List[Dict[str, Any]]] = None
    statuses: Optional[List[Dict[str, Any]]] = None


class WebhookChange(BaseModel):
    """One entry in the `changes` array of a webhook entry."""

    model_config = ConfigDict(extra="allow")

    value: WebhookValue
    field: Optional[str] = None


class WebhookEntry(BaseModel):
    """One entry in the top-level `entry` array of a webhook payload."""

    model_config = ConfigDict(extra="allow")

    id: Optional[str] = None
    changes: List[WebhookChange] = Field(default_factory=list)


class WebhookEnvelope(BaseModel):
    """The full top-level shape of every WhatsApp Cloud API webhook POST body."""

    model_config = ConfigDict(extra="allow")

    object: Optional[str] = None
    entry: List[WebhookEntry] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Normalized internal representations
# ---------------------------------------------------------------------------


class ParsedMessage(BaseModel):
    """
    A single incoming message, normalized to one flat shape regardless
    of its original WhatsApp message type.

    Fields irrelevant to a given message_type are simply left None --
    e.g. a text message has `text` set and `latitude`/`longitude` unset.
    """

    message_id: str
    from_number: str
    timestamp: datetime
    # Which business number received it (routes the message to a tenant) and the sender's WhatsApp profile name.
    phone_number_id: Optional[str] = None
    contact_name: Optional[str] = None
    message_type: IncomingMessageType

    text: Optional[str] = None

    media_id: Optional[str] = None
    mime_type: Optional[str] = None
    caption: Optional[str] = None
    filename: Optional[str] = None

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_name: Optional[str] = None
    location_address: Optional[str] = None

    contacts_data: Optional[List[Dict[str, Any]]] = None

    interactive_reply_id: Optional[str] = None
    interactive_reply_title: Optional[str] = None

    button_payload: Optional[str] = None
    button_text: Optional[str] = None

    raw: Dict[str, Any] = Field(default_factory=dict, description="The original, unmodified Meta message object.")


class ParsedStatus(BaseModel):
    """A single delivery/read status update, normalized."""

    message_id: str
    recipient_number: str
    status: str
    timestamp: datetime
    raw: Dict[str, Any] = Field(default_factory=dict)


class ParsedWebhookResult(BaseModel):
    """The full result of parsing one webhook POST body."""

    messages: List[ParsedMessage] = Field(default_factory=list)
    statuses: List[ParsedStatus] = Field(default_factory=list)
