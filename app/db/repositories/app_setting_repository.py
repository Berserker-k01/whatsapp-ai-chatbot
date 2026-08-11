from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.app_setting import AppSetting


class AppSettingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_key(self, key: str) -> Optional[AppSetting]:
        result = await self.session.execute(select(AppSetting).where(AppSetting.key == key))
        return result.scalar_one_or_none()

    async def get_all(self) -> List[AppSetting]:
        result = await self.session.execute(select(AppSetting))
        return list(result.scalars().all())

    async def upsert(self, key: str, value: str) -> AppSetting:
        existing = await self.get_by_key(key)
        if existing:
            existing.value = value
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        setting = AppSetting(key=key, value=value)
        self.session.add(setting)
        await self.session.flush()
        await self.session.refresh(setting)
        return setting
