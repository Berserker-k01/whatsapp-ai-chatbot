"""
WhatsApp templates and broadcast campaigns.

A campaign is sent with an approved template to every contact who
accepted marketing messages, optionally only those with one tag. The
recipient list is frozen when the campaign is launched. A background
runner (CampaignRunner, started with the app) sends due campaigns,
charges one credit per message, and stops the campaign as "failed" if
credits run out (launching it again resumes the remaining recipients).
Delivery and read receipts come back through the webhook.
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.constants import CreditReason, MessageRole
from app.db.session import AsyncSessionLocal
from app.models.business import Business
from app.models.marketing import Campaign, CampaignRecipient, MessageTemplate
from app.models.user import User
from app.services.conversation_service import ConversationService
from app.services.credit_service import CreditService
from app.services.memory_service import MemoryService
from app.services.user_service import tag_filter
from app.services.shared_number_service import SharedNumberService
from app.whatsapp.sender import WhatsAppSender
from app.whatsapp.template_api import PLACEHOLDER, TemplateAPI, placeholder_count

logger = logging.getLogger("app.campaigns")

META_STATUS = {"APPROVED": "approved", "PENDING": "pending", "IN_APPEAL": "pending", "REJECTED": "rejected"}
NAME_FALLBACK = {"fr": "client", "es": "cliente", "ru": "клиент"}
RECIPIENT_STATUSES = ("pending", "sent", "delivered", "read", "failed")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    """As UTC: SQLite stores datetimes without their offset, so everything is kept in UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def render_body(body: str, values: list[str]) -> str:
    return PLACEHOLDER.sub(lambda m: values[int(m.group(1)) - 1] if int(m.group(1)) <= len(values) else m.group(0), body)


def resolve_variables(variables: list[str], name: Optional[str], language: str) -> list[str]:
    fallback = NAME_FALLBACK.get((language or "en")[:2], "customer")
    return [(v.replace("{{name}}", name or fallback)).strip() or "-" for v in variables]


class MarketingService:
    def __init__(self, session: AsyncSession, business: Business) -> None:
        self.session = session
        self.business = business
        self.business_id = business.id

    # ------------------------------------------------------------ templates

    async def list_templates(self) -> list[MessageTemplate]:
        rows = await self.session.scalars(
            select(MessageTemplate).where(MessageTemplate.business_id == self.business_id).order_by(MessageTemplate.name)
        )
        return list(rows)

    async def get_template(self, template_id: uuid.UUID) -> MessageTemplate:
        template = await self.session.get(MessageTemplate, template_id)
        if template is None or template.business_id != self.business_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
        return template

    async def save_template(self, template_id: Optional[uuid.UUID], fields: dict) -> MessageTemplate:
        duplicate = await self.session.scalar(
            select(MessageTemplate.id).where(
                MessageTemplate.business_id == self.business_id,
                MessageTemplate.name == fields["name"],
                MessageTemplate.language == fields["language"],
                MessageTemplate.id != template_id if template_id else True,
            )
        )
        if duplicate:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A template with this name and language exists")
        if template_id is None:
            template = MessageTemplate(business_id=self.business_id, status="draft")
            self.session.add(template)
        else:
            template = await self.get_template(template_id)
            if template.status in ("pending", "approved"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Templates submitted to Meta cannot be edited; create a new one",
                )
            template.status, template.rejection_reason = "draft", None
        for key, value in fields.items():
            setattr(template, key, value.strip() or None if isinstance(value, str) and key in ("header", "footer") else value)
        await self.session.commit()
        await self.session.refresh(template)
        return template

    async def delete_template(self, template_id: uuid.UUID) -> None:
        template = await self.get_template(template_id)
        await self.session.execute(update(Campaign).where(Campaign.template_id == template.id).values(template_id=None))
        await self.session.delete(template)
        await self.session.commit()

    async def submit_template(self, template_id: uuid.UUID) -> MessageTemplate:
        template = await self.get_template(template_id)
        if template.status not in ("draft", "rejected"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This template was already submitted")
        api = TemplateAPI(self.business.whatsapp_business_account_id, self.business.whatsapp_access_token)
        result = await api.create(template.name, template.language, template.category, template.body, template.header, template.footer)
        template.meta_template_id = str(result.get("id") or "") or None
        template.status = META_STATUS.get(str(result.get("status", "PENDING")).upper(), "pending")
        template.rejection_reason = None
        await self.session.commit()
        await self.session.refresh(template)
        return template

    async def sync_templates(self) -> dict:
        """Pulls every template of the WhatsApp Business Account and mirrors status and text locally."""
        api = TemplateAPI(self.business.whatsapp_business_account_id, self.business.whatsapp_access_token)
        remote = await api.list()
        local = {(t.name, t.language): t for t in await self.list_templates()}
        created = updated = 0
        for item in remote:
            key = (item.get("name", ""), item.get("language", ""))
            components = {c.get("type"): c for c in item.get("components", [])}
            body = (components.get("BODY") or {}).get("text")
            if not key[0] or not body:
                continue
            template = local.get(key)
            if template is None:
                template = MessageTemplate(business_id=self.business_id, name=key[0], language=key[1])
                self.session.add(template)
                created += 1
            else:
                updated += 1
            template.body = body
            template.category = str(item.get("category", template.category or "MARKETING")).upper()[:20]
            header = components.get("HEADER") or {}
            template.header = header.get("text") if header.get("format", "TEXT") == "TEXT" else None
            template.footer = (components.get("FOOTER") or {}).get("text")
            template.status = META_STATUS.get(str(item.get("status", "")).upper(), str(item.get("status", "pending")).lower()[:20])
            template.meta_template_id = str(item.get("id") or "") or None
            reason = item.get("rejected_reason")
            template.rejection_reason = reason if reason and reason != "NONE" else None
        await self.session.commit()
        return {"created": created, "updated": updated, "total": len(remote)}

    # ------------------------------------------------------------ campaigns

    def _audience_query(self, tag: Optional[str]):
        query = select(User).where(User.business_id == self.business_id, User.marketing_opt_in.is_(True))
        if tag:
            query = query.where(tag_filter(tag))
        return query

    async def audience_size(self, tag: Optional[str]) -> int:
        return int(await self.session.scalar(select(func.count()).select_from(self._audience_query(tag).subquery())) or 0)

    async def _stats(self, campaign_ids: list[uuid.UUID]) -> dict:
        out: dict = {cid: {s: 0 for s in RECIPIENT_STATUSES} for cid in campaign_ids}
        if not campaign_ids:
            return out
        rows = await self.session.execute(
            select(CampaignRecipient.campaign_id, CampaignRecipient.status, func.count(CampaignRecipient.id))
            .where(CampaignRecipient.campaign_id.in_(campaign_ids))
            .group_by(CampaignRecipient.campaign_id, CampaignRecipient.status)
        )
        for cid, state, n in rows.all():
            out[cid][state] = int(n)
        for stats in out.values():
            stats["total"] = sum(stats[s] for s in RECIPIENT_STATUSES)
            # A message that was delivered or read was also sent.
            reached = stats["sent"] + stats["delivered"] + stats["read"]
            stats["sent_total"] = reached
            stats["delivered_total"] = stats["delivered"] + stats["read"]
            stats["delivery_rate"] = round(stats["delivered_total"] / reached, 4) if reached else 0.0
            stats["read_rate"] = round(stats["read"] / reached, 4) if reached else 0.0
            stats["failure_rate"] = round(stats["failed"] / (reached + stats["failed"]), 4) if reached + stats["failed"] else 0.0
        return out

    async def campaign_dicts(self, campaigns: list[Campaign]) -> list[dict]:
        stats = await self._stats([c.id for c in campaigns])
        template_ids = {c.template_id for c in campaigns if c.template_id}
        names = {}
        if template_ids:
            names = dict((await self.session.execute(select(MessageTemplate.id, MessageTemplate.name).where(MessageTemplate.id.in_(template_ids)))).all())
        out = []
        for c in campaigns:
            data = {col.key: getattr(c, col.key) for col in Campaign.__table__.columns}
            data["variables"] = json.loads(c.variables or "[]")
            data["template_name"] = names.get(c.template_id)
            data["stats"] = stats[c.id]
            out.append(data)
        return out

    async def list_campaigns(self) -> list[dict]:
        rows = await self.session.scalars(
            select(Campaign).where(Campaign.business_id == self.business_id).order_by(Campaign.created_at.desc())
        )
        return await self.campaign_dicts(list(rows))

    async def get_campaign(self, campaign_id: uuid.UUID) -> Campaign:
        campaign = await self.session.get(Campaign, campaign_id)
        if campaign is None or campaign.business_id != self.business_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
        return campaign

    async def save_campaign(self, campaign_id: Optional[uuid.UUID], payload) -> Campaign:
        await self.get_template(payload.template_id)
        if campaign_id is None:
            campaign = Campaign(business_id=self.business_id, status="draft")
            self.session.add(campaign)
        else:
            campaign = await self.get_campaign(campaign_id)
            if campaign.status != "draft":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft campaigns can be edited")
        campaign.name = payload.name.strip()
        campaign.template_id = payload.template_id
        campaign.audience_tag = (payload.audience_tag or "").strip().lower() or None
        campaign.variables = json.dumps([v.strip() for v in payload.variables])
        await self.session.commit()
        await self.session.refresh(campaign)
        return campaign

    async def delete_campaign(self, campaign_id: uuid.UUID) -> None:
        campaign = await self.get_campaign(campaign_id)
        if campaign.status in ("sending", "scheduled"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancel the campaign before deleting it")
        await self.session.execute(CampaignRecipient.__table__.delete().where(CampaignRecipient.campaign_id == campaign.id))
        await self.session.delete(campaign)
        await self.session.commit()

    async def launch(self, campaign_id: uuid.UUID, scheduled_at: Optional[datetime]) -> Campaign:
        campaign = await self.get_campaign(campaign_id)
        if campaign.status not in ("draft", "failed"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This campaign was already launched")
        if campaign.template_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a template")
        template = await self.get_template(campaign.template_id)
        if template.status != "approved":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The template is not approved by Meta yet")
        needed = placeholder_count(template.body)
        if len(json.loads(campaign.variables or "[]")) < needed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"This template needs {needed} variable(s)")

        existing = await self.session.scalar(select(func.count(CampaignRecipient.id)).where(CampaignRecipient.campaign_id == campaign.id))
        if not existing:  # first launch: freeze the audience
            users = list(await self.session.scalars(self._audience_query(campaign.audience_tag)))
            if not users:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No contact matches this audience")
            for user in users:
                self.session.add(CampaignRecipient(campaign_id=campaign.id, user_id=user.id, phone_number=user.phone_number, name=user.name))
        campaign.status = "scheduled"
        campaign.scheduled_at = _aware(scheduled_at) or _now()
        await self.session.commit()
        await self.session.refresh(campaign)
        CampaignRunner.wake()
        return campaign

    async def cancel(self, campaign_id: uuid.UUID) -> Campaign:
        campaign = await self.get_campaign(campaign_id)
        if campaign.status not in ("scheduled", "sending"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only scheduled or sending campaigns can be cancelled")
        campaign.status = "cancelled"
        campaign.completed_at = _now()
        await self.session.commit()
        await self.session.refresh(campaign)
        return campaign

    async def recipients(self, campaign_id: uuid.UUID, state: Optional[str], limit: int, offset: int) -> tuple[list, int]:
        await self.get_campaign(campaign_id)
        query = select(CampaignRecipient).where(CampaignRecipient.campaign_id == campaign_id)
        if state:
            query = query.where(CampaignRecipient.status == state)
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = await self.session.scalars(query.order_by(CampaignRecipient.name, CampaignRecipient.phone_number).limit(limit).offset(offset))
        return list(rows), int(total or 0)


class CampaignRunner:
    """Background loop sending due campaigns. One per process; started in the app lifespan."""

    POLL_SECONDS = 15
    BATCH = 25
    _event: Optional[asyncio.Event] = None
    _task: Optional[asyncio.Task] = None

    @classmethod
    def start(cls) -> None:
        cls._event = asyncio.Event()
        cls._task = asyncio.create_task(cls._loop(), name="campaign-runner")

    @classmethod
    async def stop(cls) -> None:
        if cls._task:
            cls._task.cancel()
            try:
                await cls._task
            except asyncio.CancelledError:
                pass

    @classmethod
    def wake(cls) -> None:
        if cls._event is not None:
            cls._event.set()

    @classmethod
    async def _loop(cls) -> None:
        while True:
            try:
                await cls.run_due()
            except Exception:
                logger.exception("Campaign runner iteration failed")
            try:
                await asyncio.wait_for(cls._event.wait(), timeout=cls.POLL_SECONDS)
            except asyncio.TimeoutError:
                pass
            cls._event.clear()

    @classmethod
    async def run_due(cls) -> None:
        async with AsyncSessionLocal() as session:
            due = list(
                await session.scalars(
                    select(Campaign.id).where(Campaign.status.in_(("scheduled", "sending")), Campaign.scheduled_at <= _now())
                )
            )
        for campaign_id in due:
            await cls.send_campaign(campaign_id)

    @classmethod
    async def send_campaign(cls, campaign_id: uuid.UUID) -> None:
        cost = 1
        async with AsyncSessionLocal() as session:
            campaign = await session.get(Campaign, campaign_id)
            if campaign is None or campaign.status not in ("scheduled", "sending"):
                return
            business = await session.get(Business, campaign.business_id)
            template = await session.get(MessageTemplate, campaign.template_id) if campaign.template_id else None
            if template is None or template.status != "approved" or not business.is_active or not business.campaigns_enabled:
                campaign.status = "failed"
                await session.commit()
                return
            if campaign.status == "scheduled":
                campaign.status = "sending"
                campaign.started_at = campaign.started_at or _now()
                await session.commit()
            variables = json.loads(campaign.variables or "[]")
            sender = WhatsAppSender(business.whatsapp_phone_number_id, business.whatsapp_access_token)
            credits = CreditService(session)
            conversations = ConversationService(session)
            memory = MemoryService(session)
            business_id, template_name, template_language, body = business.id, template.name, template.language, template.body
            on_shared = business.whatsapp_mode == "shared"
            note = f"Campaign {campaign.name}"[:255]

            while True:
                await session.refresh(campaign, attribute_names=["status"])
                if campaign.status != "sending":
                    return  # cancelled meanwhile
                batch = list(
                    await session.scalars(
                        select(CampaignRecipient)
                        .where(CampaignRecipient.campaign_id == campaign_id, CampaignRecipient.status == "pending")
                        .limit(cls.BATCH)
                    )
                )
                if not batch:
                    campaign.status = "completed"
                    campaign.completed_at = _now()
                    await session.commit()
                    logger.info("Campaign %s completed", campaign_id)
                    return
                for recipient in batch:
                    if not await credits.try_consume(business_id, cost, CreditReason.CAMPAIGN_MESSAGE.value, note=note):
                        campaign.status = "failed"
                        await session.commit()
                        logger.warning("Campaign %s stopped: no credits left", campaign_id)
                        return
                    values = resolve_variables(variables, recipient.name, template_language)
                    components = [{"type": "body", "parameters": [{"type": "text", "text": v} for v in values]}] if values else None
                    recipient.attempts += 1
                    recipient_id, user_id, phone = recipient.id, recipient.user_id, recipient.phone_number
                    try:
                        result = await sender.send_template(phone, template_name, template_language, components)
                    except Exception as exc:
                        recipient.status = "failed"
                        recipient.error = str(getattr(exc, "message", exc))[:255]
                        await session.commit()
                        await credits.refund(business_id, cost, CreditReason.ADJUSTMENT.value, note="Refund: campaign message failed")
                        continue
                    wamid = ((result or {}).get("messages") or [{}])[0].get("id")
                    recipient.wamid, recipient.status, recipient.sent_at, recipient.error = wamid, "sent", _now(), None
                    await session.commit()
                    if on_shared:
                        await SharedNumberService(session).attach(phone, business_id)
                    if user_id:
                        # Keep the campaign message in the contact's conversation, so the AI and the team see it.
                        try:
                            conversation = await conversations.get_or_create_active_conversation(business_id, user_id)
                            await memory.save_message(conversation.id, MessageRole.ASSISTANT, render_body(body, values), external_id=wamid)
                        except Exception:
                            logger.exception("Could not store campaign message for recipient %s", recipient_id)
                            await session.rollback()
                    await asyncio.sleep(0.05)
