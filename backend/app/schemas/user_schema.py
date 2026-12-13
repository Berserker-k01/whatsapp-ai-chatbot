"""
Pydantic schemas for WhatsApp contacts (the `users` table): the end
customers who talk to the business on WhatsApp.
"""

import re
import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


def normalize_phone(value: str) -> str:
    """WhatsApp ids are digits only (country code included, no '+')."""
    digits = re.sub(r"\D", "", value or "")
    if len(digits) < 6 or len(digits) > 15:
        raise ValueError("Enter the number in international format, e.g. +221 77 123 45 67")
    return digits


def normalize_tags(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    tags = []
    for raw in value.split(","):
        tag = raw.strip().lower()
        if tag and tag not in tags:
            tags.append(tag[:40])
    return ",".join(tags) or None


class UserCreate(BaseModel):
    phone_number: str = Field(..., min_length=5, max_length=25, description="International format, e.g. +221771234567")
    name: Optional[str] = Field(default=None, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    tags: Optional[str] = Field(default=None, max_length=255, description="Comma-separated tags")
    marketing_opt_in: bool = True
    notes: Optional[str] = Field(default=None, max_length=2000)

    _phone = field_validator("phone_number")(normalize_phone)
    _tags = field_validator("tags")(normalize_tags)


class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    tags: Optional[str] = Field(default=None, max_length=255)
    marketing_opt_in: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=2000)

    _tags = field_validator("tags")(normalize_tags)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_number: str
    name: Optional[str] = None
    email: Optional[str] = None
    tags: Optional[str] = None
    marketing_opt_in: bool = True
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    conversation_count: int = 0
    last_message_at: Optional[datetime] = None


class PaginatedUsers(BaseModel):
    items: list[UserRead]
    total: int
    limit: int
    offset: int


class ImportResult(BaseModel):
    created: int
    updated: int
    skipped: int
    errors: List[str]
