"""
Pydantic schemas for User request/response payloads.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """Request body for creating a new user."""

    phone_number: str = Field(..., min_length=5, max_length=20, description="Unique phone number, e.g. +923001234567")
    name: Optional[str] = Field(default=None, max_length=150, description="Optional display name.")


class UserRead(BaseModel):
    """Response representation of a user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_number: str
    name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PaginatedUsers(BaseModel):
    """Response representation of a page of users, for the admin dashboard."""

    items: list[UserRead]
    total: int
    limit: int
    offset: int
