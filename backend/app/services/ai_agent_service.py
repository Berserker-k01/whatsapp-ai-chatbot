"""AI agents of one business: CRUD and choosing which agent answers a conversation."""

import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_agent import AIAgent
from app.models.conversation import Conversation


class AIAgentService:
    def __init__(self, session: AsyncSession, business_id: uuid.UUID) -> None:
        self.session = session
        self.business_id = business_id

    async def list(self) -> list[tuple[AIAgent, int]]:
        counts = (
            select(Conversation.ai_agent_id, func.count(Conversation.id).label("n"))
            .where(Conversation.business_id == self.business_id)
            .group_by(Conversation.ai_agent_id)
            .subquery()
        )
        rows = await self.session.execute(
            select(AIAgent, func.coalesce(counts.c.n, 0))
            .outerjoin(counts, counts.c.ai_agent_id == AIAgent.id)
            .where(AIAgent.business_id == self.business_id)
            .order_by(AIAgent.is_default.desc(), AIAgent.name)
        )
        return [(a, int(n)) for a, n in rows.all()]

    async def get(self, agent_id: uuid.UUID) -> AIAgent:
        agent = await self.session.get(AIAgent, agent_id)
        if agent is None or agent.business_id != self.business_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI agent not found")
        return agent

    async def _set_only_default(self, agent: AIAgent) -> None:
        await self.session.execute(
            update(AIAgent).where(AIAgent.business_id == self.business_id, AIAgent.id != agent.id).values(is_default=False)
        )

    async def save(self, agent_id: Optional[uuid.UUID], fields: dict) -> AIAgent:
        if agent_id is None:
            agent = AIAgent(business_id=self.business_id)
            self.session.add(agent)
            has_default = await self.session.scalar(
                select(func.count(AIAgent.id)).where(AIAgent.business_id == self.business_id, AIAgent.is_default.is_(True))
            )
            if not has_default:
                fields["is_default"] = True  # the first agent answers by default
        else:
            agent = await self.get(agent_id)
        for key, value in fields.items():
            if isinstance(value, str) and key != "system_prompt":
                value = value.strip() or None if key in ("description", "model", "handoff_keywords") else value.strip()
            setattr(agent, key, value)
        if agent.is_default and not agent.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The default agent must be active")
        await self.session.flush()
        if agent.is_default:
            await self._set_only_default(agent)
        await self.session.commit()
        await self.session.refresh(agent)
        return agent

    async def delete(self, agent_id: uuid.UUID) -> None:
        agent = await self.get(agent_id)
        await self.session.execute(
            update(Conversation).where(Conversation.ai_agent_id == agent.id).values(ai_agent_id=None)
        )
        was_default = agent.is_default
        await self.session.delete(agent)
        await self.session.flush()
        if was_default:  # promote another active agent so new conversations still have one
            successor = await self.session.scalar(
                select(AIAgent)
                .where(AIAgent.business_id == self.business_id, AIAgent.is_active.is_(True))
                .order_by(AIAgent.created_at)
                .limit(1)
            )
            if successor is not None:
                successor.is_default = True
        await self.session.commit()

    async def for_conversation(self, conversation: Optional[Conversation]) -> Optional[AIAgent]:
        """The conversation's chosen agent if active, else the business default, else None (plain settings)."""
        if conversation is not None and conversation.ai_agent_id:
            agent = await self.session.get(AIAgent, conversation.ai_agent_id)
            if agent is not None and agent.is_active and agent.business_id == self.business_id:
                return agent
        return await self.session.scalar(
            select(AIAgent)
            .where(AIAgent.business_id == self.business_id, AIAgent.is_default.is_(True), AIAgent.is_active.is_(True))
            .limit(1)
        )
