"""
Shared enums and constants.

MessageRole is defined here (rather than inside the Message model)
because it's a cross-cutting concept: the ORM model, Pydantic
schemas, and the future AI orchestration layer (Phase 4+) will all
need to reference the same set of roles.
"""

import enum


class MessageRole(str, enum.Enum):
    """
    Who authored a given message in a conversation.

    Storing 'system' as an option now (even though no AI model is
    integrated yet) means the memory system can already hold system
    prompts / instructions alongside user and assistant turns, ready
    for Phase 5 AI integration without a schema change later.
    """

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class AccountRole(str, enum.Enum):
    """Dashboard roles. SUPER_ADMIN runs the platform; the others belong to one business."""

    SUPER_ADMIN = "super_admin"
    OWNER = "owner"
    ADMIN = "admin"
    AGENT = "agent"


# Roles allowed to manage a business (team, settings, WhatsApp connection).
BUSINESS_MANAGER_ROLES = {AccountRole.OWNER.value, AccountRole.ADMIN.value}


class BusinessStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class CreditReason(str, enum.Enum):
    SIGNUP_BONUS = "signup_bonus"
    TOP_UP = "top_up"
    ADJUSTMENT = "adjustment"
    AI_REPLY = "ai_reply"
    ASSISTANT_QUERY = "assistant_query"
    CAMPAIGN_MESSAGE = "campaign_message"
    PURCHASE = "purchase"
    SUBSCRIPTION = "subscription"
    PLAN_EXPIRED = "plan_expired"
