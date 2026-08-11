"""
Analytics service.

All numbers here are real aggregations over the existing users,
conversations, and messages tables -- no mocked/fake data. Metrics
that would require data we don't currently store (e.g. true AI
response latency) are intentionally not included rather than faked.
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import MessageRole
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_overview(self) -> Dict[str, int]:
        total_users = (await self.session.execute(select(func.count(User.id)))).scalar_one()
        total_conversations = (await self.session.execute(select(func.count(Conversation.id)))).scalar_one()
        total_messages = (await self.session.execute(select(func.count(Message.id)))).scalar_one()

        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        messages_today = (
            await self.session.execute(
                select(func.count(Message.id)).where(Message.created_at >= today_start)
            )
        ).scalar_one()

        assistant_messages = (
            await self.session.execute(
                select(func.count(Message.id)).where(Message.role == MessageRole.ASSISTANT)
            )
        ).scalar_one()

        return {
            "total_users": total_users,
            "total_conversations": total_conversations,
            "total_messages": total_messages,
            "messages_today": messages_today,
            "ai_replies_sent": assistant_messages,
        }

    async def get_messages_timeseries(self, days: int = 7) -> List[Dict[str, object]]:
        """Returns message counts per day for the last `days` days, oldest first."""
        start_date = (datetime.now(timezone.utc) - timedelta(days=days - 1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        result = await self.session.execute(
            select(Message.created_at, Message.role).where(Message.created_at >= start_date)
        )
        rows = result.all()

        counts: Dict[str, int] = {}
        for i in range(days):
            day_key = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
            counts[day_key] = 0

        for created_at, _role in rows:
            day_key = created_at.strftime("%Y-%m-%d")
            if day_key in counts:
                counts[day_key] += 1

        return [{"date": day, "count": count} for day, count in counts.items()]

    async def get_most_active_users(self, limit: int = 5) -> List[Dict[str, object]]:
        """Users ranked by message count, real data only."""
        stmt = (
            select(User.phone_number, User.name, func.count(Message.id).label("message_count"))
            .join(Conversation, Conversation.user_id == User.id)
            .join(Message, Message.conversation_id == Conversation.id)
            .group_by(User.id)
            .order_by(func.count(Message.id).desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return [
            {"phone_number": row.phone_number, "name": row.name, "message_count": row.message_count}
            for row in result.all()
        ]
