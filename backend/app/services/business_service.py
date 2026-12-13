"""Businesses (tenants): creation with an owner, profile updates, platform-wide listing."""

import uuid
from typing import Dict, List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.constants import AccountRole, CreditReason
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.account import Account
from app.models.business import Business
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.account_service import AccountService
from app.services.credit_service import CreditService
from app.services.shared_number_service import generate_code, normalize_code

settings = get_settings()


class BusinessService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, business_id: uuid.UUID) -> Business:
        business = await self.session.get(Business, business_id)
        if business is None:
            raise NotFoundException(message="Business not found.")
        return business

    async def create_with_owner(
        self,
        *,
        name: str,
        owner_email: str,
        owner_password: str,
        owner_name: str,
        currency: str = "USD",
        language: str = "en",
        country: Optional[str] = None,
        timezone: str = "UTC",
        initial_credits: int = 0,
        created_by: Optional[uuid.UUID] = None,
    ) -> tuple[Business, Account]:
        business = Business(
            name=name.strip(),
            currency=currency.upper(),
            language=language,
            country=country.upper() if country else None,
            timezone=timezone,
            credits_balance=0,
            wa_code=await generate_code(self.session, name),
        )
        self.session.add(business)
        await self.session.flush()
        owner = await AccountService(self.session).create(
            email=owner_email,
            password=owner_password,
            full_name=owner_name,
            role=AccountRole.OWNER.value,
            business_id=business.id,
            commit=False,
        )
        await self.session.commit()
        if initial_credits > 0:
            await CreditService(self.session).adjust(
                business.id, initial_credits, CreditReason.SIGNUP_BONUS.value, note="Welcome credits", account_id=created_by
            )
            await self.session.refresh(business)
        return business, owner

    async def update(self, business: Business, **fields) -> Business:
        if "wa_code" in fields:
            code = normalize_code(fields["wa_code"])
            if code is None:
                raise BadRequestException(message="A code is 3 to 20 letters (A-Z) or digits.")
            taken = await self.session.scalar(select(Business.id).where(Business.wa_code == code, Business.id != business.id))
            if taken is not None:
                raise ConflictException(message="This code is already used by another business.")
            fields["wa_code"] = code
        phone_id = fields.get("whatsapp_phone_number_id")
        if phone_id and phone_id == settings.whatsapp_phone_number_id:
            raise ConflictException(message="This is the shared Wasell number; it cannot be connected as a business's own number.")
        if phone_id and business.evo_instance:
            raise ConflictException(message="Remove the WhatsApp linked by QR code before connecting a number through Meta.")
        if "whatsapp_phone_number_id" in fields and not phone_id:
            # Back on the shared number: forget the details of the number it had.
            fields.setdefault("whatsapp_display_number", None)
            fields.setdefault("whatsapp_verified_name", None)
            if not business.wa_code:
                fields["wa_code"] = await generate_code(self.session, business.name)
        if "whatsapp_phone_number_id" in fields and fields["whatsapp_phone_number_id"]:
            taken = await self.session.execute(
                select(Business.id).where(
                    Business.whatsapp_phone_number_id == fields["whatsapp_phone_number_id"], Business.id != business.id
                )
            )
            if taken.scalar_one_or_none() is not None:
                raise ConflictException(message="This WhatsApp number is already connected to another business.")
        for key, value in fields.items():
            setattr(business, key, value)
        await self.session.commit()
        await self.session.refresh(business)
        return business

    async def resolve_for_phone_number_id(self, phone_number_id: Optional[str]) -> Optional[Business]:
        """
        The business that connected this WhatsApp number as its own (dedicated number).

        Returns None for the shared Wasell number (WHATSAPP_PHONE_NUMBER_ID): there,
        SharedNumberService picks the business from the customer's code or last choice.
        """
        if not phone_number_id:
            return None
        result = await self.session.execute(select(Business).where(Business.whatsapp_phone_number_id == phone_number_id))
        return result.scalar_one_or_none()

    async def list_with_stats(self, search: str = "", limit: int = 50, offset: int = 0) -> tuple[List[Dict], int]:
        contacts = select(func.count(User.id)).where(User.business_id == Business.id).scalar_subquery()
        conversations = select(func.count(Conversation.id)).where(Conversation.business_id == Business.id).scalar_subquery()
        messages = (
            select(func.count(Message.id))
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Conversation.business_id == Business.id)
            .scalar_subquery()
        )
        team = select(func.count(Account.id)).where(Account.business_id == Business.id).scalar_subquery()
        owner_email = (
            select(Account.email)
            .where(Account.business_id == Business.id, Account.role == AccountRole.OWNER.value)
            .order_by(Account.created_at.asc())
            .limit(1)
            .scalar_subquery()
        )

        stmt = select(Business, contacts, conversations, messages, team, owner_email)
        count = select(func.count(Business.id))
        if search:
            pattern = f"%{search.strip().lower()}%"
            cond = or_(
                func.lower(Business.name).like(pattern),
                Business.id.in_(select(Account.business_id).where(func.lower(Account.email).like(pattern))),
            )
            stmt, count = stmt.where(cond), count.where(cond)

        rows = await self.session.execute(stmt.order_by(Business.created_at.desc()).limit(limit).offset(offset))
        items = [
            {
                "business": b,
                "contacts": c or 0,
                "conversations": cv or 0,
                "messages": m or 0,
                "team_size": t or 0,
                "owner_email": o,
            }
            for b, c, cv, m, t, o in rows.all()
        ]
        return items, (await self.session.execute(count)).scalar_one()
