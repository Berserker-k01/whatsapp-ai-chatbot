"""Inbox: conversations of the current business, human replies and handoff."""

import uuid
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.core.constants import MessageRole
from app.db.session import get_db
from app.models.user import User
from app.schemas.conversation_schema import (
    ConversationCreate,
    ConversationRead,
    ConversationUpdate,
    ConversationWithMessages,
    ConversationWithUser,
    HumanReply,
    PaginatedConversations,
)
from app.schemas.message_schema import MessageRead
from app.schemas.response_schema import SuccessResponse
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService
from app.utils.response_utils import build_success_response
from app.services.shared_number_service import SharedNumberService
from app.whatsapp.channel import sender_for

router = APIRouter(tags=["Conversations"])


@router.get("/conversations", response_model=SuccessResponse[PaginatedConversations])
async def list_conversations(
    mode: Optional[Literal["ai", "human", "closed"]] = None,
    assigned: Optional[Literal["me", "unassigned"]] = None,
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total, counts = await ConversationService(db).inbox(
        tenant.business_id, tenant.account.id, mode=mode, assigned=assigned, search=search, limit=limit, offset=offset
    )
    return build_success_response(
        message="Conversations retrieved successfully.",
        data=PaginatedConversations(
            items=[ConversationWithUser.model_validate(r) for r in rows], total=total, limit=limit, offset=offset, counts=counts
        ),
    )


@router.post("/conversations", response_model=SuccessResponse[ConversationRead], status_code=status.HTTP_201_CREATED)
async def create_conversation(payload: ConversationCreate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    conversation = await ConversationService(db).create_conversation(tenant.business_id, user_id=payload.user_id, title=payload.title)
    return build_success_response(message="Conversation created successfully.", data=ConversationRead.model_validate(conversation))


@router.get("/conversations/{conversation_id}", response_model=SuccessResponse[ConversationWithMessages])
async def get_conversation(conversation_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    service = ConversationService(db)
    conversation = await service.get_conversation(conversation_id, business_id=tenant.business_id, with_messages=True)
    data = await service.inbox_row(tenant.business_id, conversation)
    data["messages"] = [MessageRead.model_validate(m) for m in sorted(conversation.messages, key=lambda m: m.created_at)]
    return build_success_response(message="Conversation retrieved successfully.", data=ConversationWithMessages.model_validate(data))


@router.patch("/conversations/{conversation_id}", response_model=SuccessResponse[ConversationWithUser])
async def update_conversation(
    conversation_id: uuid.UUID, payload: ConversationUpdate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    """Take over (mode=human), give back to the AI (mode=ai), close, assign, or switch AI agent."""
    service = ConversationService(db)
    conversation = await service.update_routing(tenant.business_id, conversation_id, payload.model_dump(exclude_unset=True))
    return build_success_response(message="Conversation updated.", data=ConversationWithUser.model_validate(await service.inbox_row(tenant.business_id, conversation)))


@router.post("/conversations/{conversation_id}/reply", response_model=SuccessResponse[MessageRead], status_code=status.HTTP_201_CREATED)
async def human_reply(
    conversation_id: uuid.UUID, payload: HumanReply, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    """
    A team member answers the customer on WhatsApp from the inbox. The
    conversation switches to human mode (the AI stops answering) and is
    assigned to the sender if nobody had it. Free text only reaches the
    customer within 24 hours of their last message (Meta's rule).
    """
    service = ConversationService(db)
    conversation = await service.get_conversation(conversation_id, business_id=tenant.business_id)
    user = await db.get(User, conversation.user_id)
    business = tenant.business
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty message")
    result = await sender_for(db, business).send_text(to=user.phone_number, body=text)
    wamid = ((result or {}).get("messages") or [{}])[0].get("id")
    await SharedNumberService(db).attach_if_shared(business, user.phone_number)

    if conversation.mode != "human":
        conversation.mode = "human"
        conversation.handoff_reason = conversation.handoff_reason or "Taken over from the inbox"
    if conversation.assigned_account_id is None and not tenant.account.is_super_admin:
        conversation.assigned_account_id = tenant.account.id
    author = None if tenant.account.is_super_admin else tenant.account.id
    message = await MemoryService(db).save_message(
        conversation_id=conversation.id, role=MessageRole.ASSISTANT, content=text, external_id=wamid, author_account_id=author
    )
    return build_success_response(message="Reply sent.", data=MessageRead.model_validate(message))


@router.get("/users/{user_id}/conversations", response_model=SuccessResponse[List[ConversationRead]])
async def get_user_conversations(user_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    conversations = await ConversationService(db).get_conversations_for_user(tenant.business_id, user_id)
    return build_success_response(message="Conversations retrieved successfully.", data=[ConversationRead.model_validate(c) for c in conversations])


@router.delete("/conversations/{conversation_id}", response_model=SuccessResponse[None])
async def delete_conversation(conversation_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await ConversationService(db).delete_conversation(tenant.business_id, conversation_id)
    return build_success_response(message="Conversation deleted successfully.")
