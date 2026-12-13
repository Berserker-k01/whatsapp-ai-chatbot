"""
App setting service.

Known editable keys: gemini_model, ai_auto_reply_enabled,
ai_max_history_messages, system_prompt. Any key with no DB row yet
falls back to the .env-configured default, so the dashboard always
shows a sensible current value even before the admin saves anything.
"""

import uuid
from typing import Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.constants import DEFAULT_SYSTEM_PROMPT
from app.config.settings import get_settings
from app.db.repositories.app_setting_repository import AppSettingRepository

settings = get_settings()

KNOWN_KEYS = [
    "gemini_model",
    "gemini_temperature",
    "gemini_max_tokens",
    "ai_auto_reply_enabled",
    "ai_max_history_messages",
    "system_prompt",
]


def _default_for(key: str) -> str:
    defaults = {
        "gemini_model": settings.gemini_model,
        "gemini_temperature": "0.7",
        "gemini_max_tokens": "512",
        "ai_auto_reply_enabled": str(settings.ai_auto_reply_enabled),
        "ai_max_history_messages": str(settings.ai_max_history_messages),
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
    }
    return defaults.get(key, "")


class AppSettingService:
    def __init__(self, session: AsyncSession, business_id: uuid.UUID) -> None:
        self.session = session
        self.repository = AppSettingRepository(session, business_id)

    async def get_all(self) -> Dict[str, str]:
        rows = {row.key: row.value for row in await self.repository.get_all()}
        return {key: rows.get(key, _default_for(key)) for key in KNOWN_KEYS}

    async def get_value(self, key: str) -> str:
        row = await self.repository.get_by_key(key)
        return row.value if row else _default_for(key)

    async def set_value(self, key: str, value: str) -> str:
        row = await self.repository.upsert(key, value)
        await self.session.commit()
        return row.value

    async def get_effective_gemini_model(self) -> str:
        return await self.get_value("gemini_model")

    async def get_effective_temperature(self) -> float:
        try:
            return float(await self.get_value("gemini_temperature"))
        except ValueError:
            return 0.7

    async def get_effective_max_tokens(self) -> int:
        try:
            return int(await self.get_value("gemini_max_tokens"))
        except ValueError:
            return 512

    async def get_effective_system_prompt(self) -> str:
        return await self.get_value("system_prompt")

    async def get_effective_max_history(self) -> int:
        try:
            return int(await self.get_value("ai_max_history_messages"))
        except ValueError:
            return settings.ai_max_history_messages

    async def get_effective_auto_reply_enabled(self) -> bool:
        return (await self.get_value("ai_auto_reply_enabled")).lower() == "true"
