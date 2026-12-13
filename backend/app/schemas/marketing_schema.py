"""WhatsApp templates and campaigns."""

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

TemplateCategory = Literal["MARKETING", "UTILITY", "AUTHENTICATION"]


class TemplateWrite(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    language: str = Field(default="en", min_length=2, max_length=10)
    category: TemplateCategory = "MARKETING"
    body: str = Field(min_length=1, max_length=1024)
    header: Optional[str] = Field(default=None, max_length=60)
    footer: Optional[str] = Field(default=None, max_length=60)

    @field_validator("name")
    @classmethod
    def _meta_name(cls, value: str) -> str:
        # Meta: lowercase letters, digits and underscores only.
        import re

        value = re.sub(r"[^a-z0-9_]+", "_", value.strip().lower()).strip("_")
        if not value:
            raise ValueError("Use letters, digits and underscores")
        return value


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    language: str
    category: str
    body: str
    header: Optional[str] = None
    footer: Optional[str] = None
    status: str
    meta_template_id: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    variable_count: int = 0


class CampaignWrite(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    template_id: uuid.UUID
    audience_tag: Optional[str] = Field(default=None, max_length=60)
    # Values for {{1}}, {{2}}…; "{{name}}" is replaced by each contact's name.
    variables: List[str] = Field(default_factory=list, max_length=20)


class CampaignLaunch(BaseModel):
    scheduled_at: Optional[datetime] = None  # empty: send now


class CampaignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    template_id: Optional[uuid.UUID] = None
    template_name: Optional[str] = None
    audience_tag: Optional[str] = None
    variables: List[str] = Field(default_factory=list)
    status: str
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    stats: dict = Field(default_factory=dict)


class RecipientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_number: str
    name: Optional[str] = None
    status: str
    error: Optional[str] = None
    sent_at: Optional[datetime] = None
