"""Picks how a business sends WhatsApp messages: Meta Cloud API, or its number linked by QR code."""

from typing import Union

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.business import Business
from app.whatsapp.qr_sender import QrSender
from app.whatsapp.sender import WhatsAppSender


def sender_for(session: AsyncSession, business: Business) -> Union[WhatsAppSender, QrSender]:
    if business.whatsapp_mode == "qr":
        return QrSender(session, business)
    return WhatsAppSender(business.whatsapp_phone_number_id, business.whatsapp_access_token)
