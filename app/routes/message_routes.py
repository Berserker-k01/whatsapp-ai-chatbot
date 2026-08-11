"""
Message routes.

Exposes endpoints for saving a message into a conversation and
retrieving that conversation's chat history -- the two operations
that make up the memory system's public API surface.
"""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.message_schema import MessageCreate, MessageRead
from app.schemas.response_schema import SuccessResponse
from app.services.memory_service import MemoryService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/conversations/{conversation_id}/messages", tags=["Messages"])


@router.post(
    "",
    response_model=SuccessResponse[MessageRead],
    status_code=status.HTTP_201_CREATED,
    summary="Save a message into a conversation",
)
async def save_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Stores a user, assistant, or system message into the given conversation."""
    service = MemoryService(db)
    message = await service.save_message(conversation_id=conversation_id, role=payload.role, content=payload.content)
    return build_success_response(message="Message saved successfully.", data=MessageRead.model_validate(message))


@router.get(
    "",
    response_model=SuccessResponse[List[MessageRead]],
    status_code=status.HTTP_200_OK,
    summary="Get chat history for a conversation",
)
async def get_chat_history(
    conversation_id: uuid.UUID,
    limit: Optional[int] = Query(default=None, ge=1, description="Return only the most recent N messages."),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Retrieves the message history for a conversation, oldest first."""
    service = MemoryService(db)
    messages = await service.get_chat_history(conversation_id, limit=limit)
    return build_success_response(
        message="Chat history retrieved successfully.",
        data=[MessageRead.model_validate(m) for m in messages],
    )
