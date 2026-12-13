"""
AI orchestrator.

Builds the context for one reply and calls Gemini:

1. the AI agent answering the conversation (its prompt, model,
   temperature) or, without agents, the business's AI settings;
2. business facts (name, date, currency) and the rules for handing the
   conversation to a human;
3. who the customer is (name, tags, unpaid balance);
4. the product catalog (names, prices, stock) when the agent uses it;
5. the knowledge-base passages closest to the customer's message (RAG);
6. a rolling summary of older messages (long-term memory), plus the
   most recent messages verbatim.

If the model ends its reply with [HANDOFF], the token is removed and
the caller switches the conversation to a human.
"""

import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import GeminiClient
from app.core.constants import MessageRole
from app.core.money import currency_decimals
from app.models.ai_agent import AIAgent
from app.models.business import Business
from app.models.commerce import Invoice, Party
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.ai_agent_service import AIAgentService
from app.services.app_setting_service import AppSettingService
from app.services.commerce_service import OPEN_STATUSES, CommerceService, business_today
from app.services.knowledge_service import KnowledgeService
from app.services.memory_service import MemoryService

logger = logging.getLogger("app.ai.orchestrator")

HANDOFF_TOKEN = "[HANDOFF]"
SUMMARY_BATCH = 10  # summarize once this many messages have left the context window

HANDOFF_MESSAGES = {
    "en": "Thanks! A member of our team will reply to you shortly.",
    "fr": "Merci ! Un membre de notre équipe va vous répondre très vite.",
    "es": "¡Gracias! Un miembro de nuestro equipo le responderá en breve.",
    "ru": "Спасибо! Сотрудник нашей команды скоро вам ответит.",
}


def handoff_message(language: str) -> str:
    return HANDOFF_MESSAGES.get((language or "en")[:2], HANDOFF_MESSAGES["en"])


def matched_handoff_keyword(agent: Optional[AIAgent], text: str) -> Optional[str]:
    """The agent's handoff keyword found in the customer's message, if any (whole words, case-insensitive)."""
    if agent is None or not agent.handoff_keywords or not text:
        return None
    for keyword in (k.strip() for k in agent.handoff_keywords.split(",")):
        if keyword and re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text, flags=re.IGNORECASE):
            return keyword
    return None


@dataclass
class AIReply:
    text: str
    handoff: bool = False
    sources: List[dict] = field(default_factory=list)
    message: Optional[Message] = None


class AIOrchestrator:
    """Generates (and stores) AI replies for conversations of one business."""

    def __init__(self, session: AsyncSession, business_id: uuid.UUID) -> None:
        self.session = session
        self.business_id = business_id
        self.memory_service = MemoryService(session)
        self.app_setting_service = AppSettingService(session, business_id)
        self.agent_service = AIAgentService(session, business_id)
        self.llm_client = GeminiClient()

    # ------------------------------------------------------------- context

    async def _customer_block(self, user: Optional[User], business: Business) -> str:
        if user is None:
            return ""
        lines = [f"Name: {user.name or 'unknown'}", f"WhatsApp: +{user.phone_number}"]
        if user.tags:
            lines.append(f"Tags: {user.tags}")
        tail = user.phone_number[-9:]
        party = await self.session.scalar(
            select(Party).where(Party.business_id == self.business_id, Party.phone.like(f"%{tail}")).limit(1)
        ) if len(tail) >= 6 else None
        if party is not None:
            rows = await self.session.execute(
                select(Invoice.number, Invoice.total, Invoice.amount_paid, Invoice.due_date).where(
                    Invoice.party_id == party.id, Invoice.kind == "sale", Invoice.status.in_(OPEN_STATUSES)
                )
            )
            places = currency_decimals(business.currency)
            unpaid = [
                f"{number} ({Decimal(total) - Decimal(paid):,.{places}f} {business.currency} due"
                + (f" by {due.isoformat()})" if due else ")")
                for number, total, paid, due in rows.all()
            ]
            lines.append("Unpaid invoices: " + (", ".join(unpaid) if unpaid else "none"))
        return "\n".join(lines)

    async def _catalog_block(self, business: Business) -> str:
        items = await CommerceService(self.session, business).catalog_for_ai()
        if not items:
            return ""
        places = currency_decimals(business.currency)
        lines = []
        for item in items:
            if item.kind == "service":
                availability = "service"
            elif Decimal(item.stock_quantity or 0) > 0:
                availability = "in stock"
            else:
                availability = "out of stock"
            name = item.name + (f" ({item.sku})" if item.sku else "")
            line = f"- {name}: {Decimal(item.sale_price):,.{places}f} {business.currency} per {item.unit}, {availability}"
            if item.description:
                line += f". {item.description[:160]}"
            lines.append(line)
        return "\n".join(lines)

    async def build_system_prompt(
        self,
        agent: Optional[AIAgent],
        business: Business,
        user: Optional[User],
        latest_text: str,
        summary: Optional[str],
        handed_back: bool = False,
    ) -> tuple[str, List[dict]]:
        base = agent.system_prompt if agent else await self.app_setting_service.get_effective_system_prompt()
        today = business_today(business)
        parts = [
            base.strip(),
            "## Context\n"
            f'You answer WhatsApp messages for the business "{business.name}". '
            f"Today is {today.isoformat()} (time zone {business.timezone}). Prices are in {business.currency}.\n"
            "Reply in the customer's language, briefly, in a style suited to WhatsApp (no markdown headings).\n"
            "Never invent prices, stock levels, policies or facts that are not given here. If you do not know, say so "
            "and offer to connect the customer with a team member.",
            "## Human handoff\n"
            "If the customer asks to talk to a person, is upset, or needs something you cannot do (complaints, refunds, "
            f"special orders, payment problems), say briefly that a team member will take over and end your reply with {HANDOFF_TOKEN}. "
            "Use the token only in a reply that tells the customer a team member will take over. Do not hand over just because "
            "a product is out of stock, a detail is missing, or the customer wants to be told when an item is back: answer, offer "
            "alternatives or ask a question instead.",
        ]
        if handed_back:
            # Without this, the earlier handoff in the history nudges the model into handing over again.
            parts.append(
                "## Back from the team\n"
                "A team member already handled this conversation and has handed it back to you. That earlier handoff "
                "is finished: answer the new message yourself, and hand over again only if the new message itself calls for it."
            )
        customer = await self._customer_block(user, business)
        if customer:
            parts.append("## Customer\n" + customer)
        if summary:
            parts.append("## Earlier in this conversation (summary)\n" + summary)
        if agent is None or agent.use_catalog:
            catalog = await self._catalog_block(business)
            if catalog:
                parts.append("## Product catalog\n" + catalog)
        sources: List[dict] = []
        if (agent is None or agent.use_knowledge) and latest_text:
            try:
                sources = await KnowledgeService(self.session, self.business_id, self.llm_client).search(latest_text)
            except Exception:
                logger.exception("Knowledge search failed; answering without documents.")
            if sources:
                passages = "\n\n".join(f"[{i + 1}] ({s['filename']})\n{s['content']}" for i, s in enumerate(sources))
                parts.append(
                    "## Reference documents\nUse these passages from the business's documents when relevant. "
                    "Prefer them over general knowledge.\n\n" + passages
                )
        return "\n\n".join(parts), sources

    async def _generate(self, agent: Optional[AIAgent], history: List[Dict[str, str]], system_prompt: str) -> AIReply:
        settings = self.app_setting_service
        text = await self.llm_client.generate_reply(
            history,
            system_prompt=system_prompt,
            model_override=(agent.model if agent and agent.model else await settings.get_effective_gemini_model()),
            temperature=agent.temperature if agent else await settings.get_effective_temperature(),
            max_output_tokens=await settings.get_effective_max_tokens(),
        )
        handoff = HANDOFF_TOKEN in text
        text = text.replace(HANDOFF_TOKEN, "").strip()
        return AIReply(text=text, handoff=handoff)

    # ------------------------------------------------------------- replies

    async def generate_and_save_reply(self, conversation_id: uuid.UUID) -> AIReply:
        conversation = await self.session.get(Conversation, conversation_id)
        business = await self.session.get(Business, self.business_id)
        user = await self.session.get(User, conversation.user_id)
        agent = await self.agent_service.for_conversation(conversation)

        window = await self.app_setting_service.get_effective_max_history()
        total = await self.memory_service.repository.count_for_conversation(conversation_id)
        # Everything not yet summarized, but never more than window + one summary batch.
        limit = min(max(window, total - (conversation.summarized_count or 0)), window + SUMMARY_BATCH)
        history = await self.memory_service.as_llm_context(conversation_id, limit=limit)
        latest = next((h["content"] for h in reversed(history) if h["role"] == MessageRole.USER.value), "")

        handed_back = (
            await self.session.scalar(
                select(Message.id)
                .where(Message.conversation_id == conversation_id, Message.author_account_id.is_not(None))
                .limit(1)
            )
        ) is not None
        system_prompt, sources = await self.build_system_prompt(
            agent, business, user, latest, conversation.summary, handed_back=handed_back
        )
        reply = await self._generate(agent, history, system_prompt)
        reply.sources = sources
        if not reply.text:
            reply.text = handoff_message(business.language) if reply.handoff else ""
        if not reply.text:
            from app.ai.exceptions import AIGenerationError

            raise AIGenerationError(message="Gemini returned an empty response.")
        reply.message = await self.memory_service.save_message(
            conversation_id=conversation_id, role=MessageRole.ASSISTANT, content=reply.text
        )
        logger.info(
            "AI reply stored (conversation_id=%s, agent=%s, sources=%d, handoff=%s)",
            conversation_id,
            agent.name if agent else "settings",
            len(sources),
            reply.handoff,
        )
        return reply

    async def preview(self, agent: Optional[AIAgent], message: str) -> AIReply:
        """Test console: answers one message with the agent's full context, stores nothing."""
        business = await self.session.get(Business, self.business_id)
        system_prompt, sources = await self.build_system_prompt(agent, business, None, message, None)
        reply = await self._generate(agent, [{"role": "user", "content": message}], system_prompt)
        reply.sources = sources
        if not reply.text and reply.handoff:
            reply.text = handoff_message(business.language)
        return reply

    # -------------------------------------------------------------- memory

    async def maybe_summarize(self, conversation_id: uuid.UUID) -> bool:
        """
        Long-term memory: once SUMMARY_BATCH messages have scrolled out of
        the context window, fold them (with the previous summary) into
        conversation.summary. Returns True if the summary changed.
        """
        conversation = await self.session.get(Conversation, conversation_id)
        window = await self.app_setting_service.get_effective_max_history()
        total = await self.memory_service.repository.count_for_conversation(conversation_id)
        done = conversation.summarized_count or 0
        cutoff = total - window
        if cutoff - done < SUMMARY_BATCH:
            return False
        messages = await self.memory_service.repository.get_range(conversation_id, offset=done, limit=cutoff - done)
        transcript = "\n".join(
            f"{'Customer' if m.role == MessageRole.USER else 'Business'}: {m.content[:800]}" for m in messages
        )
        prompt = (
            (f"Current summary:\n{conversation.summary}\n\n" if conversation.summary else "")
            + f"New messages:\n{transcript}\n\n"
            "Write an updated summary of this customer conversation in at most 120 words. Keep facts that matter "
            "for future replies: who the customer is, what they asked for or ordered, prices quoted, promises made, "
            "open issues. Write it in the language the customer uses."
        )
        summary = await self.llm_client.complete(
            prompt, system_prompt="You summarize customer conversations for a business's records.", max_output_tokens=300
        )
        conversation.summary = summary
        conversation.summarized_count = cutoff
        await self.session.commit()
        logger.info("Conversation %s summarized up to message %d", conversation_id, cutoff)
        return True
