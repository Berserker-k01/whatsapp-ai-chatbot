import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Language = Literal["en", "fr", "es", "ru"]


def _check_email(value: str) -> str:
    value = value.strip().lower()
    local, _, domain = value.partition("@")
    if not local or "." not in domain or " " in value:
        raise ValueError("Invalid email address")
    return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=200)


class RegisterRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=150)
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    language: Language = "en"
    country: Optional[str] = Field(default=None, min_length=2, max_length=2)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)

    _email = field_validator("email")(_check_email)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    business_id: Optional[uuid.UUID] = None
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class BusinessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    country: Optional[str] = None
    currency: str
    language: str
    timezone: str
    status: str
    plan: str
    # Extra credits (never expire); plan_credits: the subscription's credits for the current period.
    credits_balance: int
    plan_id: Optional[uuid.UUID] = None
    plan_credits: int = 0
    total_credits: int = 0
    subscription_status: str = "none"
    subscription_started_at: Optional[datetime] = None
    subscription_ends_at: Optional[datetime] = None
    ai_paused: bool = False
    whatsapp_phone_number_id: Optional[str] = None
    whatsapp_business_account_id: Optional[str] = None
    whatsapp_display_number: Optional[str] = None
    whatsapp_verified_name: Optional[str] = None
    # shared: reached through the Wasell number with wa_code; dedicated: its own number through Meta;
    # qr: its own number linked by QR code (Evolution API).
    whatsapp_mode: str = "shared"
    evo_state: Optional[str] = None
    evo_number: Optional[str] = None
    wa_code: Optional[str] = None
    shared_link: Optional[str] = None
    campaigns_enabled: bool = True
    created_at: datetime


class BusinessReadPrivate(BusinessRead):
    """What the business's own managers see: never the token itself, only whether one is set."""

    whatsapp_access_token_set: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeResponse(BaseModel):
    account: AccountRead
    business: Optional[BusinessRead] = None
