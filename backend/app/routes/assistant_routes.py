"""
Dashboard AI assistant.

Lets an authenticated admin ask business questions from the dashboard
("how many messages today?"). The reply is grounded in real figures
from AnalyticsService -- the model is told to say a figure is not
available rather than invent one. Sales, receivables and stock come
from the billing and inventory modules.
"""

from datetime import date
from typing import List, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import GeminiClient
from app.auth.dependencies import Tenant, get_tenant
from app.config.settings import get_settings
from app.core.constants import CreditReason
from app.db.session import get_db
from app.schemas.response_schema import SuccessResponse
from app.services.analytics_service import AnalyticsService
from app.services.app_setting_service import AppSettingService
from app.services.commerce_service import CommerceService
from app.services.credit_service import CreditService
from app.services.report_service import ReportService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/assistant", tags=["Assistant"])
settings = get_settings()

LANGUAGE_NAMES = {"en": "English", "fr": "French", "es": "Spanish", "ru": "Russian"}


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantChatRequest(BaseModel):
    messages: List[ChatTurn] = Field(min_length=1, max_length=30)
    language: Literal["en", "fr", "es", "ru"] = "en"
    currency: str = Field(default="USD", min_length=3, max_length=3)


class AssistantChatResponse(BaseModel):
    reply: str


def _sales_block(summary: dict, month: dict, low_stock: list) -> str:
    def money(value: float) -> str:
        return f"{value:,.2f}"

    days = ", ".join(f"{d['date']}: {money(d['total'])}" for d in summary["daily_sales"][-7:])
    items = ", ".join(f"{i['name']} ({money(i['revenue'])}, qty {i['quantity']:g})" for i in month["top_items"][:5]) or "none"
    customers = ", ".join(f"{c['name']} ({money(c['total'])})" for c in month["top_customers"][:5]) or "none"
    return (
        "Sales and inventory (real data, amounts in the business currency):\n"
        f"- Today ({summary['today']}): sales {money(summary['sales_today'])}; yesterday: {money(summary['sales_yesterday'])}\n"
        f"- This month: sales {money(month['total'])} on {month['invoice_count']} invoices, tax {money(month['tax'])}, "
        f"gross profit {money(month['gross_profit'])}, purchases {money(month['purchases'])}\n"
        f"- Sales per day, last 7 days: {days}\n"
        f"- Top items this month (revenue before tax): {items}\n"
        f"- Top customers this month: {customers}\n"
        f"- Owed to the business (unpaid sales invoices): {money(summary['receivable'])}\n"
        f"- Owed to suppliers (unpaid bills): {money(summary['payable'])}\n"
        f"- Active items: {summary['item_count']}; low stock: {', '.join(low_stock) or 'none'}\n"
    )


def _build_system_prompt(
    business_name: str, overview: dict, timeseries: list, top_users: list, language: str, currency: str, sales: str
) -> str:
    days = ", ".join(f"{d['date']}: {d['count']}" for d in timeseries)
    users = ", ".join(f"{u.get('name') or u.get('phone_number')}: {u.get('message_count')}" for u in top_users) or "none"
    return (
        f"You are Wasell Assistant, the business assistant of \"{business_name}\" inside the Wasell dashboard. "
        f"Always answer in {LANGUAGE_NAMES[language]}. Be concise and use short lists when useful. "
        f"The business's display currency is {currency}.\n\n"
        "Only use the figures below. If the user asks for something not listed, say clearly that "
        "this data is not available; never invent numbers. Sales figures only count issued invoices "
        "(drafts and cancelled invoices are excluded).\n\n"
        "WhatsApp activity (real data):\n"
        f"- Total customers (WhatsApp users): {overview['total_users']}\n"
        f"- Total conversations: {overview['total_conversations']}\n"
        f"- Total messages: {overview['total_messages']}\n"
        f"- Messages today (UTC): {overview['messages_today']}\n"
        f"- AI replies sent: {overview['ai_replies_sent']}\n"
        f"- Messages per day, last 7 days: {days}\n"
        f"- Most active customers (messages): {users}\n\n"
        + sales
    )


@router.post("/chat", response_model=SuccessResponse[AssistantChatResponse])
async def assistant_chat(
    payload: AssistantChatRequest,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
) -> dict:
    business_id = tenant.business_id
    business_name = tenant.business.name
    analytics = AnalyticsService(db, business_id)
    overview = await analytics.get_overview()
    timeseries = await analytics.get_messages_timeseries(days=7)
    top_users = await analytics.get_most_active_users(limit=5)

    commerce = CommerceService(db, tenant.business)
    summary = await commerce.dashboard_summary()
    today = date.fromisoformat(summary["today"])
    month = await ReportService(db, business_id).sales(today.replace(day=1), today, top=5)
    low_items, _ = await commerce.list_items(None, None, True, True, 10, 0)
    sales = _sales_block(summary, month, [i["name"] for i in low_items])

    settings_service = AppSettingService(db, business_id)
    system_prompt = _build_system_prompt(
        business_name, overview, timeseries, top_users, payload.language, tenant.business.currency, sales
    )
    model = await settings_service.get_effective_gemini_model()

    credits = CreditService(db)
    cost = settings.ai_reply_credit_cost
    if not await credits.try_consume(business_id, cost, CreditReason.ASSISTANT_QUERY.value):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="Not enough credits")
    try:
        reply = await GeminiClient().generate_reply(
            [turn.model_dump() for turn in payload.messages],
            system_prompt=system_prompt,
            model_override=model,
            temperature=0.3,
            max_output_tokens=800,
        )
    except Exception:
        await credits.refund(business_id, cost, CreditReason.ADJUSTMENT.value, note="Refund: assistant failed")
        raise

    return build_success_response(message="Assistant reply generated.", data=AssistantChatResponse(reply=reply))
