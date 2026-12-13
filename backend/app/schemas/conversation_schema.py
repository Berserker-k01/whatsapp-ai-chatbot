"""Pydantic schemas for conversations (the inbox)."""

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.message_schema import MessageRead

ConversationMode = Literal["ai", "human", "closed"]


class ConversationCreate(BaseModel):
    user_id: uuid.UUID = Field(..., description="The contact this conversation belongs to.")
    title: Optional[str] = Field(default=None, max_length=255)


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: Optional[str] = None
    mode: str = "ai"
    assigned_account_id: Optional[uuid.UUID] = None
    ai_agent_id: Optional[uuid.UUID] = None
    handoff_reason: Optional[str] = None
    summary: Optional[str] = None
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ConversationWithUser(ConversationRead):
    """Inbox row: the conversation with its contact and the last message."""

    user_phone_number: Optional[str] = None
    user_name: Optional[str] = None
    assigned_name: Optional[str] = None
    last_message: Optional[str] = None
    last_message_role: Optional[str] = None


class ConversationWithMessages(ConversationWithUser):
    messages: List[MessageRead] = Field(default_factory=list)


class PaginatedConversations(BaseModel):
    items: List[ConversationWithUser]
    total: int
    limit: int
    offset: int
    counts: dict = Field(default_factory=dict)  # per mode, plus "mine" and "unassigned"


class ConversationUpdate(BaseModel):
    mode: Optional[ConversationMode] = None
    assigned_account_id: Optional[uuid.UUID] = None  # send null to unassign
    ai_agent_id: Optional[uuid.UUID] = None  # send null to use the default agent


class HumanReply(BaseModel):
    text: str = Field(min_length=1, max_length=4096)
