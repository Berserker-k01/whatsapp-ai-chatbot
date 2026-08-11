"""
Conversation service.

Business logic for conversations: validates that the owning user
exists before creating a conversation, and centralizes not-found
handling for conversation lookups.
"""

import uuid
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.db.repositories.conversation_repository import ConversationRepository
from app.services.user_service import UserService
from app.models.conversation import Conversation


class ConversationService:
    """Encapsulates conversation-related business rules."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ConversationRepository(session)
        self.user_service = UserService(session)

    async def create_conversation(self, user_id: uuid.UUID, title: Optional[str] = None) -> Conversation:
        """
        Creates a new conversation for a user.

        Raises NotFoundException (via UserService) if the user_id
        does not correspond to an existing user -- prevents orphaned
        conversations from ever being created.
        """
        await self.user_service.get_user(user_id)
        conversation = await self.repository.create(user_id=user_id, title=title)
        await self.session.commit()
        return conversation

    async def get_conversation(self, conversation_id: uuid.UUID, with_messages: bool = False) -> Conversation:
        """Fetches a conversation by id, raising NotFoundException if missing."""
        conversation = await self.repository.get_by_id(conversation_id, with_messages=with_messages)
        if conversation is None:
            raise NotFoundException(
                message="Conversation not found.",
                details={"conversation_id": str(conversation_id)},
            )
        return conversation

    async def get_conversations_for_user(self, user_id: uuid.UUID) -> List[Conversation]:
        """Lists all conversations belonging to a user (validates the user exists first)."""
        await self.user_service.get_user(user_id)
        return await self.repository.get_by_user_id(user_id)

    async def delete_conversation(self, conversation_id: uuid.UUID) -> None:
        """Deletes a conversation (and, via cascade, all of its messages)."""
        conversation = await self.get_conversation(conversation_id)
        await self.repository.delete(conversation)
        await self.session.commit()

    async def get_or_create_active_conversation(self, user_id: uuid.UUID) -> Conversation:
        """
        Returns the user's most recent conversation, or starts a new
        one if they have none yet.

        Used by the WhatsApp webhook receiver: an incoming message
        needs a conversation thread to be saved into, without the
        sender ever having called POST /conversations explicitly.
        Keeping "most recent conversation" as the active one is a
        deliberately simple policy -- Phase 4+ can replace this with
        session-timeout or explicit "new chat" logic without touching
        anything outside this one method.
        """
        existing_conversations = await self.repository.get_by_user_id(user_id)
        if existing_conversations:
            return existing_conversations[0]

        return await self.create_conversation(user_id=user_id, title="WhatsApp Conversation")

    async def list_all_conversations(self, limit: int = 50, offset: int = 0) -> tuple[List[Conversation], int]:
        """Returns a page of conversations across all users, plus the total count (admin dashboard)."""
        conversations = await self.repository.get_all(limit=limit, offset=offset)
        total = await self.repository.count_all()
        return conversations, total
