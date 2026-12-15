"""Request/response bodies for business, team, credits and super admin routes."""

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.auth.schemas import AccountRead, BusinessRead, BusinessReadPrivate, Language, _check_email

TeamRole = Literal["admin", "agent"]


class BusinessUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    country: Optional[str] = Field(default=None, min_length=2, max_length=2)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    language: Optional[Language] = None
    timezone: Optional[str] = Field(default=None, min_length=1, max_length=64)
    whatsapp_phone_number_id: Optional[str] = Field(default=None, max_length=64)
    whatsapp_business_account_id: Optional[str] = Field(default=None, max_length=64)
    # Write-only. Send "" to remove the stored token.
    whatsapp_access_token: Optional[str] = Field(default=None, max_length=1000)
    # Code customers send to the shared Wasell number (3-20 letters or digits).
    wa_code: Optional[str] = Field(default=None, min_length=3, max_length=21)


class WhatsAppConnectConfig(BaseModel):
    embedded_signup: bool
    app_id: Optional[str] = None
    config_id: Optional[str] = None
    graph_version: str
    shared_number: Optional[str] = None
    shared_campaigns: bool = False
    # The QR code connection (Evolution API) is available on this platform.
    qr_enabled: bool = False


class WhatsAppConnectRequest(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    phone_number_id: str = Field(min_length=1, max_length=64, pattern=r"^\d+$")
    waba_id: str = Field(min_length=1, max_length=64, pattern=r"^\d+$")
    # The number stays on the WhatsApp Business app too (coexistence): no Cloud API registration.
    coexistence: bool = False


class WhatsAppConnectResult(BaseModel):
    business: "BusinessReadPrivate"
    warnings: List[str] = []


class TeamMemberCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=200)
    role: TeamRole = "agent"

    _email = field_validator("email")(_check_email)


class TeamMemberUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[TeamRole] = None
    is_active: Optional[bool] = None


class CreditTransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: int
    balance_after: int
    reason: str
    note: Optional[str] = None
    created_at: datetime


class CreditsPage(BaseModel):
    # Total usable now = plan_credits (current period) + extra_credits (never expire).
    balance: int
    plan_credits: int = 0
    extra_credits: int = 0
    items: List[CreditTransactionRead]
    total: int
    limit: int
    offset: int


class CreditAdjustRequest(BaseModel):
    amount: int = Field(ge=-1_000_000, le=1_000_000)
    note: Optional[str] = Field(default=None, max_length=255)


# ---- Super admin ----

class AdminBusinessCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    owner_email: str = Field(min_length=3, max_length=255)
    owner_name: str = Field(min_length=2, max_length=150)
    owner_password: str = Field(min_length=8, max_length=200)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    language: Language = "en"
    country: Optional[str] = Field(default=None, min_length=2, max_length=2)
    initial_credits: int = Field(default=0, ge=0, le=1_000_000)

    _email = field_validator("owner_email")(_check_email)


class AdminBusinessUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    status: Optional[Literal["active", "suspended"]] = None
    plan: Optional[str] = Field(default=None, min_length=1, max_length=30)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    language: Optional[Language] = None
    country: Optional[str] = Field(default=None, min_length=2, max_length=2)


class AdminBusinessRow(BusinessRead):
    contacts: int
    conversations: int
    messages: int
    team_size: int
    owner_email: Optional[str] = None


class AdminBusinessPage(BaseModel):
    items: List[AdminBusinessRow]
    total: int
    limit: int
    offset: int


class AdminBusinessDetail(BaseModel):
    business: BusinessRead
    team: List[AccountRead]
    overview: dict
    transactions: List[CreditTransactionRead]


class AdminAccountRow(AccountRead):
    business_name: Optional[str] = None


class AdminAccountPage(BaseModel):
    items: List[AdminAccountRow]
    total: int
    limit: int
    offset: int


class AdminAccountUpdate(BaseModel):
    is_active: Optional[bool] = None


class QrStartRequest(BaseModel):
    accept_risks: bool = False


class QrUsage(BaseModel):
    sent_24h: int
    daily_limit: int
    sent_1h: int
    hourly_limit: int
    warmup: bool


class QrStatus(BaseModel):
    """State of a number linked by QR code. qr is a PNG data URL, shown until the phone is linked."""

    state: Optional[str] = None
    number: Optional[str] = None
    qr: Optional[str] = None
    pairing_code: Optional[str] = None
    usage: Optional[QrUsage] = None
    contact_window_hours: int
