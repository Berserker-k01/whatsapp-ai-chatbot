"""Messages of a conversation of the current business."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant
from app.db.session import get_db
from app.schemas.message_schema import MessageCreate, MessageRead
from app.schemas.response_schema import SuccessResponse
from app.services.conversation_service import ConversationService
from app.services.memory_service import MemoryService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/conversations/{conversation_id}/messages", tags=["Messages"])


@router.post("", response_model=SuccessResponse[MessageRead], status_code=status.HTTP_201_CREATED)
async def save_message(conversation_id: uuid.UUID, payload: MessageCreate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    await ConversationService(db).get_conversation(conversation_id, business_id=tenant.business_id)
    message = await MemoryService(db).save_message(conversation_id=conversation_id, role=payload.role, content=payload.content)
    return build_success_response(message="Message saved successfully.", data=MessageRead.model_validate(message))


@router.get("", response_model=SuccessResponse[List[MessageRead]])
async def get_chat_history(
    conversation_id: uuid.UUID,
    limit: Optional[int] = Query(default=None, ge=1),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    await ConversationService(db).get_conversation(conversation_id, business_id=tenant.business_id)
    messages = await MemoryService(db).get_chat_history(conversation_id, limit=limit)
    return build_success_response(message="Chat history retrieved successfully.", data=[MessageRead.model_validate(m) for m in messages])
