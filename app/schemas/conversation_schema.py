"""
Pydantic schemas for Conversation request/response payloads.
"""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.message_schema import MessageRead


class ConversationCreate(BaseModel):
    """Request body for starting a new conversation."""

    user_id: uuid.UUID = Field(..., description="The user this conversation belongs to.")
    title: Optional[str] = Field(default=None, max_length=255, description="Optional conversation title.")


class ConversationRead(BaseModel):
    """Response representation of a conversation (without its messages)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConversationWithMessages(ConversationRead):
    """Response representation of a conversation including its full message history."""

    messages: List[MessageRead] = Field(default_factory=list)


class ConversationWithUser(ConversationRead):
    """Conversation enriched with the owning user's phone number, for dashboard list views."""

    user_phone_number: Optional[str] = None
    user_name: Optional[str] = None


class PaginatedConversations(BaseModel):
    items: List[ConversationWithUser]
    total: int
    limit: int
    offset: int
