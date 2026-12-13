"""
Pydantic schemas for Message request/response payloads.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import MessageRole


class MessageCreate(BaseModel):
    """Request body for saving a new message into a conversation."""

    role: MessageRole = Field(..., description="Who authored this message: user, assistant, or system.")
    content: str = Field(..., min_length=1, description="The message text.")


class MessageRead(BaseModel):
    """Response representation of a single message."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime
    author_account_id: Optional[uuid.UUID] = None
    external_id: Optional[str] = None
