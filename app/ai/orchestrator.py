"""
AI orchestrator.

Ties together conversation memory (Phase 2's MemoryService) and the
Gemini client: load history for a conversation, generate a reply,
save that reply back into memory as an ASSISTANT-role message. This
is the single entry point Phase 3's WhatsApp layer calls -- it never
talks to Gemini directly.
"""

import logging

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import GeminiClient
from app.config.settings import get_settings
from app.core.constants import MessageRole
from app.models.message import Message
from app.services.app_setting_service import AppSettingService
from app.services.memory_service import MemoryService

logger = logging.getLogger("app.ai.orchestrator")
settings = get_settings()


class AIOrchestrator:
    """Generates and stores an AI reply for a given conversation."""

    def __init__(self, session: AsyncSession) -> None:
        self.memory_service = MemoryService(session)
        self.app_setting_service = AppSettingService(session)
        self.llm_client = GeminiClient()

    async def generate_and_save_reply(self, conversation_id: uuid.UUID) -> Message:
        """
        Loads recent history for the conversation, generates a reply
        via Gemini (using dashboard-editable settings when present,
        .env defaults otherwise), and saves it as an ASSISTANT
        message -- returning the saved Message so the caller (the
        WhatsApp layer) can send its .content back to the user.
        """
        max_history = await self.app_setting_service.get_effective_max_history()
        system_prompt = await self.app_setting_service.get_effective_system_prompt()
        model_override = await self.app_setting_service.get_effective_gemini_model()
        temperature = await self.app_setting_service.get_effective_temperature()
        max_tokens = await self.app_setting_service.get_effective_max_tokens()

        history = await self.memory_service.as_llm_context(conversation_id, limit=max_history)

        reply_text = await self.llm_client.generate_reply(
            history,
            system_prompt=system_prompt,
            model_override=model_override,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        reply_message = await self.memory_service.save_message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content=reply_text,
        )

        logger.info("Generated and stored AI reply for conversation_id=%s", conversation_id)
        return reply_message
