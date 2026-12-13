"""
Memory service.

This is the conversation memory system referenced throughout Phase 2:
it saves each turn (user or assistant message) and reconstructs
chat history in a shape ready to hand to an LLM as context, once
Phase 5 (AI model integration) begins.

Nothing here calls any AI model -- it only stores and retrieves.
The `as_llm_context` method exists purely to define *the contract*
future AI code will use, without importing or depending on any
LLM SDK.
"""

import uuid
from typing import Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MessageRole
from app.db.repositories.message_repository import MessageRepository
from app.models.message import Message
from app.services.conversation_service import ConversationService


class MemoryService:
    """
    Conversation memory system.

    Responsible for persisting messages and reconstructing history
    for a given conversation -- the storage backbone that future AI
    orchestration will read from and write to.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = MessageRepository(session)
        self.conversation_service = ConversationService(session)

    async def save_message(
        self,
        conversation_id: uuid.UUID,
        role: MessageRole,
        content: str,
        external_id: Optional[str] = None,
        author_account_id: Optional[uuid.UUID] = None,
    ) -> Message:
        """
        Stores a single message (user, assistant, or system) into a
        conversation. Validates the conversation exists first, so no
        message can ever be orphaned.
        """
        await self.conversation_service.get_conversation(conversation_id)
        message = await self.repository.create(
            conversation_id=conversation_id,
            role=role,
            content=content,
            external_id=external_id,
            author_account_id=author_account_id,
        )
        await self.session.commit()
        return message

    async def is_duplicate(self, external_id: str) -> bool:
        """True if this WhatsApp message id was already stored (Meta re-delivered the webhook)."""
        return await self.repository.exists_external_id(external_id)

    async def get_chat_history(self, conversation_id: uuid.UUID, limit: Optional[int] = None) -> List[Message]:
        """
        Returns the full (or most recent `limit`) message history for
        a conversation, oldest first -- ready for display or for
        assembling into LLM context.
        """
        await self.conversation_service.get_conversation(conversation_id)
        return await self.repository.get_by_conversation_id(conversation_id, limit=limit)

    async def as_llm_context(self, conversation_id: uuid.UUID, limit: Optional[int] = None) -> List[Dict[str, str]]:
        """
        Returns the conversation history as a list of plain
        {"role": ..., "content": ...} dicts -- the exact shape most
        LLM chat APIs (including Anthropic's) expect as message
        history. No AI model is called here; this only formats data
        already in storage, ready for Phase 5 to consume directly.
        """
        messages = await self.get_chat_history(conversation_id, limit=limit)
        return [{"role": message.role.value, "content": message.content} for message in messages]
