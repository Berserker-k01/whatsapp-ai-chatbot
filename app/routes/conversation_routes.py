"""
Conversation routes.

Exposes endpoints for creating, retrieving, listing, and deleting
conversations.
"""

import uuid
from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_admin
from app.db.session import get_db
from app.schemas.conversation_schema import (
    ConversationCreate,
    ConversationRead,
    ConversationWithMessages,
    ConversationWithUser,
    PaginatedConversations,
)
from app.schemas.response_schema import SuccessResponse
from app.services.conversation_service import ConversationService
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["Conversations"])


@router.get(
    "/conversations",
    response_model=SuccessResponse[PaginatedConversations],
    status_code=status.HTTP_200_OK,
    summary="List all conversations, across all users (paginated, admin dashboard)",
)
async def list_all_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    """Lists conversations newest-first across all users. Requires admin auth (Phase 5)."""
    service = ConversationService(db)
    conversations, total = await service.list_all_conversations(limit=limit, offset=offset)
    items = [
        ConversationWithUser(
            id=c.id,
            user_id=c.user_id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            user_phone_number=c.user.phone_number if c.user else None,
            user_name=c.user.name if c.user else None,
        )
        for c in conversations
    ]
    return build_success_response(
        message="Conversations retrieved successfully.",
        data=PaginatedConversations(items=items, total=total, limit=limit, offset=offset),
    )


@router.post(
    "/conversations",
    response_model=SuccessResponse[ConversationRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation",
)
async def create_conversation(payload: ConversationCreate, db: AsyncSession = Depends(get_db)) -> dict:
    """Starts a new conversation for an existing user."""
    service = ConversationService(db)
    conversation = await service.create_conversation(user_id=payload.user_id, title=payload.title)
    return build_success_response(
        message="Conversation created successfully.",
        data=ConversationRead.model_validate(conversation),
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=SuccessResponse[ConversationWithMessages],
    status_code=status.HTTP_200_OK,
    summary="Get a conversation (with its messages)",
)
async def get_conversation(conversation_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Fetches a conversation along with its full message history."""
    service = ConversationService(db)
    conversation = await service.get_conversation(conversation_id, with_messages=True)
    return build_success_response(
        message="Conversation retrieved successfully.",
        data=ConversationWithMessages.model_validate(conversation),
    )


@router.get(
    "/users/{user_id}/conversations",
    response_model=SuccessResponse[List[ConversationRead]],
    status_code=status.HTTP_200_OK,
    summary="List all conversations for a user",
)
async def get_user_conversations(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Lists every conversation belonging to a given user, newest first."""
    service = ConversationService(db)
    conversations = await service.get_conversations_for_user(user_id)
    return build_success_response(
        message="Conversations retrieved successfully.",
        data=[ConversationRead.model_validate(c) for c in conversations],
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete a conversation",
)
async def delete_conversation(conversation_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Deletes a conversation and all of its messages."""
    service = ConversationService(db)
    await service.delete_conversation(conversation_id)
    return build_success_response(message="Conversation deleted successfully.")
