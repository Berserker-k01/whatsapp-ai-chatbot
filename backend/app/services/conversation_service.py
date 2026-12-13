"""
Conversation service.

Public lookups take the caller's business_id and treat a conversation
from another business as not found. `business_id=None` is reserved for
internal callers (the WhatsApp pipeline) that already resolved it.
"""

import uuid
from typing import List, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.db.repositories.conversation_repository import ConversationRepository
from app.models.account import Account
from app.models.ai_agent import AIAgent
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.user_service import UserService


class ConversationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ConversationRepository(session)
        self.user_service = UserService(session)

    async def create_conversation(self, business_id: uuid.UUID, user_id: uuid.UUID, title: Optional[str] = None) -> Conversation:
        await self.user_service.get_user(business_id, user_id)
        conversation = await self.repository.create(business_id=business_id, user_id=user_id, title=title)
        await self.session.commit()
        return conversation

    async def get_conversation(self, conversation_id: uuid.UUID, business_id: Optional[uuid.UUID] = None, with_messages: bool = False) -> Conversation:
        conversation = await self.repository.get_by_id(conversation_id, with_messages=with_messages)
        if conversation is None or (business_id is not None and conversation.business_id != business_id):
            raise NotFoundException(message="Conversation not found.", details={"conversation_id": str(conversation_id)})
        return conversation

    async def get_conversations_for_user(self, business_id: uuid.UUID, user_id: uuid.UUID) -> List[Conversation]:
        await self.user_service.get_user(business_id, user_id)
        return await self.repository.get_by_user_id(user_id)

    async def delete_conversation(self, business_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        # with_messages: the cascade needs them loaded (no lazy loading in async sessions).
        conversation = await self.get_conversation(conversation_id, business_id=business_id, with_messages=True)
        await self.repository.delete(conversation)
        await self.session.commit()

    async def get_or_create_active_conversation(self, business_id: uuid.UUID, user_id: uuid.UUID) -> Conversation:
        """The customer's most recent conversation, or a new one. Used by the WhatsApp webhook."""
        existing = await self.repository.get_by_user_id(user_id)
        if existing:
            return existing[0]
        conversation = await self.repository.create(business_id=business_id, user_id=user_id, title="WhatsApp Conversation")
        await self.session.commit()
        return conversation

    async def list_all_conversations(self, business_id: uuid.UUID, limit: int = 50, offset: int = 0) -> tuple[List[Conversation], int]:
        conversations = await self.repository.get_all(business_id, limit=limit, offset=offset)
        total = await self.repository.count_all(business_id)
        return conversations, total

    # ------------------------------------------------------------------ inbox

    def _last_message(self, column):
        return (
            select(column)
            .where(Message.conversation_id == Conversation.id)
            .order_by(Message.created_at.desc())
            .limit(1)
            .correlate(Conversation)
            .scalar_subquery()
        )

    async def inbox(
        self,
        business_id: uuid.UUID,
        account_id: uuid.UUID,
        mode: Optional[str] = None,
        assigned: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict], int, dict]:
        """
        Inbox rows, most recent activity first. `assigned` is "me",
        "unassigned" or empty. Returns (rows, total, counts).
        """
        base = select(Conversation).join(User, User.id == Conversation.user_id).where(Conversation.business_id == business_id)
        if mode:
            base = base.where(Conversation.mode == mode)
        if assigned == "me":
            base = base.where(Conversation.assigned_account_id == account_id)
        elif assigned == "unassigned":
            base = base.where(Conversation.assigned_account_id.is_(None))
        if search:
            like = f"%{search.strip()}%"
            base = base.where(or_(User.name.ilike(like), User.phone_number.ilike(like)))
        total = await self.session.scalar(select(func.count()).select_from(base.subquery()))

        query = (
            base.add_columns(
                User.phone_number,
                User.name,
                Account.full_name,
                self._last_message(Message.content).label("last_content"),
                self._last_message(Message.role).label("last_role"),
            )
            .outerjoin(Account, Account.id == Conversation.assigned_account_id)
            .order_by(func.coalesce(Conversation.last_message_at, Conversation.updated_at).desc())
            .limit(limit)
            .offset(offset)
        )
        rows = []
        for conversation, phone, name, assigned_name, last_content, last_role in (await self.session.execute(query)).all():
            data = {c.key: getattr(conversation, c.key) for c in Conversation.__table__.columns}
            data.update(
                user_phone_number=phone,
                user_name=name,
                assigned_name=assigned_name,
                last_message=(last_content or "")[:160] or None,
                last_message_role=getattr(last_role, "value", last_role),
            )
            rows.append(data)

        counts = {"all": 0, "ai": 0, "human": 0, "closed": 0, "mine": 0, "unassigned_human": 0}
        for mode_value, n in (
            await self.session.execute(
                select(Conversation.mode, func.count(Conversation.id))
                .where(Conversation.business_id == business_id)
                .group_by(Conversation.mode)
            )
        ).all():
            counts[mode_value] = int(n)
            counts["all"] += int(n)
        counts["mine"] = int(
            await self.session.scalar(
                select(func.count(Conversation.id)).where(
                    Conversation.business_id == business_id,
                    Conversation.assigned_account_id == account_id,
                    Conversation.mode != "closed",
                )
            )
            or 0
        )
        counts["unassigned_human"] = int(
            await self.session.scalar(
                select(func.count(Conversation.id)).where(
                    Conversation.business_id == business_id,
                    Conversation.mode == "human",
                    Conversation.assigned_account_id.is_(None),
                )
            )
            or 0
        )
        return rows, int(total or 0), counts

    async def inbox_row(self, business_id: uuid.UUID, conversation: Conversation) -> dict:
        user = await self.session.get(User, conversation.user_id)
        assigned = await self.session.get(Account, conversation.assigned_account_id) if conversation.assigned_account_id else None
        data = {c.key: getattr(conversation, c.key) for c in Conversation.__table__.columns}
        data.update(
            user_phone_number=user.phone_number if user else None,
            user_name=user.name if user else None,
            assigned_name=assigned.full_name if assigned else None,
        )
        return data

    async def update_routing(self, business_id: uuid.UUID, conversation_id: uuid.UUID, fields: dict) -> Conversation:
        """Changes mode, assignee or AI agent. Assignee and agent must belong to the business."""
        conversation = await self.get_conversation(conversation_id, business_id=business_id)
        if "assigned_account_id" in fields and fields["assigned_account_id"] is not None:
            account = await self.session.get(Account, fields["assigned_account_id"])
            if account is None or account.business_id != business_id or not account.is_active:
                raise NotFoundException(message="Team member not found.")
        if "ai_agent_id" in fields and fields["ai_agent_id"] is not None:
            agent = await self.session.get(AIAgent, fields["ai_agent_id"])
            if agent is None or agent.business_id != business_id:
                raise NotFoundException(message="AI agent not found.")
        for key, value in fields.items():
            setattr(conversation, key, value)
        if fields.get("mode") == "ai":
            conversation.handoff_reason = None
        await self.session.commit()
        await self.session.refresh(conversation)
        return conversation

    async def hand_off(self, conversation: Conversation, reason: str) -> None:
        conversation.mode = "human"
        conversation.handoff_reason = reason[:255]
        await self.session.commit()
