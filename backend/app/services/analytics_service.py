"""
Analytics service.

Real aggregations only, no mocked data. Business analytics are scoped
to one business; platform_overview() is the super admin's view across
all businesses.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import BusinessStatus, MessageRole
from app.models.account import Account
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User


def _today_start() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


class AnalyticsService:
    def __init__(self, session: AsyncSession, business_id: Optional[uuid.UUID] = None) -> None:
        """business_id=None aggregates across every business (super admin only)."""
        self.session = session
        self.business_id = business_id

    def _scope_messages(self, stmt):
        stmt = stmt.join(Conversation, Conversation.id == Message.conversation_id)
        return stmt.where(Conversation.business_id == self.business_id) if self.business_id else stmt

    async def _scalar(self, stmt) -> int:
        return (await self.session.execute(stmt)).scalar_one() or 0

    async def get_overview(self) -> Dict[str, int]:
        users = select(func.count(User.id))
        conversations = select(func.count(Conversation.id))
        if self.business_id:
            users = users.where(User.business_id == self.business_id)
            conversations = conversations.where(Conversation.business_id == self.business_id)
        return {
            "total_users": await self._scalar(users),
            "total_conversations": await self._scalar(conversations),
            "total_messages": await self._scalar(self._scope_messages(select(func.count(Message.id)))),
            "messages_today": await self._scalar(
                self._scope_messages(select(func.count(Message.id))).where(Message.created_at >= _today_start())
            ),
            "ai_replies_sent": await self._scalar(
                self._scope_messages(select(func.count(Message.id))).where(Message.role == MessageRole.ASSISTANT)
            ),
        }

    async def get_messages_timeseries(self, days: int = 7) -> List[Dict[str, object]]:
        """Message counts per UTC day for the last `days` days, oldest first."""
        start = (datetime.now(timezone.utc) - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
        rows = await self.session.execute(self._scope_messages(select(Message.created_at)).where(Message.created_at >= start))
        counts = {(start + timedelta(days=i)).strftime("%Y-%m-%d"): 0 for i in range(days)}
        for (created_at,) in rows.all():
            key = created_at.strftime("%Y-%m-%d")
            if key in counts:
                counts[key] += 1
        return [{"date": day, "count": count} for day, count in counts.items()]

    async def get_most_active_users(self, limit: int = 5) -> List[Dict[str, object]]:
        stmt = (
            select(User.phone_number, User.name, func.count(Message.id).label("message_count"))
            .join(Conversation, Conversation.user_id == User.id)
            .join(Message, Message.conversation_id == Conversation.id)
            .group_by(User.id)
            .order_by(func.count(Message.id).desc())
            .limit(limit)
        )
        if self.business_id:
            stmt = stmt.where(User.business_id == self.business_id)
        result = await self.session.execute(stmt)
        return [{"phone_number": r.phone_number, "name": r.name, "message_count": r.message_count} for r in result.all()]

    async def platform_overview(self) -> Dict[str, int]:
        """Super admin dashboard: totals across every business."""
        overview = await self.get_overview()
        overview.update(
            {
                "total_businesses": await self._scalar(select(func.count(Business.id))),
                "active_businesses": await self._scalar(
                    select(func.count(Business.id)).where(Business.status == BusinessStatus.ACTIVE.value)
                ),
                "suspended_businesses": await self._scalar(
                    select(func.count(Business.id)).where(Business.status == BusinessStatus.SUSPENDED.value)
                ),
                "total_accounts": await self._scalar(select(func.count(Account.id))),
                "credits_outstanding": await self._scalar(select(func.coalesce(func.sum(Business.credits_balance), 0))),
                "new_businesses_7d": await self._scalar(
                    select(func.count(Business.id)).where(Business.created_at >= _today_start() - timedelta(days=6))
                ),
            }
        )
        return overview
