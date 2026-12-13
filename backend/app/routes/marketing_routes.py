"""WhatsApp templates, campaigns and reports (campaigns, sales)."""

import uuid
from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.db.session import get_db
from app.schemas.commerce_schema import Page
from app.schemas.marketing_schema import CampaignLaunch, CampaignRead, CampaignWrite, RecipientRead, TemplateRead, TemplateWrite
from app.schemas.response_schema import SuccessResponse
from app.services.commerce_service import business_today
from app.services.marketing_service import MarketingService
from app.services.report_service import ReportService
from app.utils.response_utils import build_success_response
from app.whatsapp.template_api import placeholder_count

router = APIRouter(tags=["Marketing"])


async def require_campaigns(tenant: Tenant = Depends(require_manager)) -> Tenant:
    """Templates and campaigns go out from the business's own number, never the shared Wasell one (unless allowed in .env)."""
    if not tenant.business.campaigns_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Templates and campaigns need a WhatsApp number of your own. Connect one in Settings.",
        )
    return tenant


def _svc(tenant: Tenant, db: AsyncSession) -> MarketingService:
    return MarketingService(db, tenant.business)


def _template(t) -> TemplateRead:
    return TemplateRead.model_validate(t).model_copy(update={"variable_count": placeholder_count(t.body)})


# ---- Templates ----

@router.get("/templates", response_model=SuccessResponse[list[TemplateRead]])
async def list_templates(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return build_success_response(message="Templates retrieved.", data=[_template(t) for t in await _svc(tenant, db).list_templates()])


@router.post("/templates", response_model=SuccessResponse[TemplateRead], status_code=status.HTTP_201_CREATED)
async def create_template(payload: TemplateWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    return build_success_response(message="Template created.", data=_template(await _svc(tenant, db).save_template(None, payload.model_dump())))


@router.put("/templates/{template_id}", response_model=SuccessResponse[TemplateRead])
async def update_template(
    template_id: uuid.UUID, payload: TemplateWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    template = await _svc(tenant, db).save_template(template_id, payload.model_dump())
    return build_success_response(message="Template updated.", data=_template(template))


@router.delete("/templates/{template_id}", response_model=SuccessResponse[None])
async def delete_template(template_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_template(template_id)
    return build_success_response(message="Template deleted.")


@router.post("/templates/{template_id}/submit", response_model=SuccessResponse[TemplateRead])
async def submit_template(template_id: uuid.UUID, tenant: Tenant = Depends(require_campaigns), db: AsyncSession = Depends(get_db)) -> dict:
    """Sends the template to Meta for review."""
    return build_success_response(message="Template submitted to Meta.", data=_template(await _svc(tenant, db).submit_template(template_id)))


@router.post("/templates/sync", response_model=SuccessResponse[dict])
async def sync_templates(tenant: Tenant = Depends(require_campaigns), db: AsyncSession = Depends(get_db)) -> dict:
    """Imports templates and review results from the WhatsApp Business Account."""
    return build_success_response(message="Templates synced.", data=await _svc(tenant, db).sync_templates())


# ---- Campaigns ----

@router.get("/campaigns", response_model=SuccessResponse[list[CampaignRead]])
async def list_campaigns(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    rows = await _svc(tenant, db).list_campaigns()
    return build_success_response(message="Campaigns retrieved.", data=[CampaignRead.model_validate(r) for r in rows])


@router.get("/campaigns/audience", response_model=SuccessResponse[dict])
async def audience(
    tag: Optional[str] = Query(default=None, max_length=60), tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)
) -> dict:
    return build_success_response(message="Audience size.", data={"count": await _svc(tenant, db).audience_size(tag)})


async def _one(svc: MarketingService, campaign) -> CampaignRead:
    return CampaignRead.model_validate((await svc.campaign_dicts([campaign]))[0])


@router.post("/campaigns", response_model=SuccessResponse[CampaignRead], status_code=status.HTTP_201_CREATED)
async def create_campaign(payload: CampaignWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    svc = _svc(tenant, db)
    return build_success_response(message="Campaign created.", data=await _one(svc, await svc.save_campaign(None, payload)))


@router.get("/campaigns/{campaign_id}", response_model=SuccessResponse[CampaignRead])
async def get_campaign(campaign_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    svc = _svc(tenant, db)
    return build_success_response(message="Campaign retrieved.", data=await _one(svc, await svc.get_campaign(campaign_id)))


@router.put("/campaigns/{campaign_id}", response_model=SuccessResponse[CampaignRead])
async def update_campaign(
    campaign_id: uuid.UUID, payload: CampaignWrite, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)
) -> dict:
    svc = _svc(tenant, db)
    return build_success_response(message="Campaign updated.", data=await _one(svc, await svc.save_campaign(campaign_id, payload)))


@router.post("/campaigns/{campaign_id}/launch", response_model=SuccessResponse[CampaignRead])
async def launch_campaign(
    campaign_id: uuid.UUID, payload: CampaignLaunch, tenant: Tenant = Depends(require_campaigns), db: AsyncSession = Depends(get_db)
) -> dict:
    svc = _svc(tenant, db)
    return build_success_response(message="Campaign launched.", data=await _one(svc, await svc.launch(campaign_id, payload.scheduled_at)))


@router.post("/campaigns/{campaign_id}/cancel", response_model=SuccessResponse[CampaignRead])
async def cancel_campaign(campaign_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    svc = _svc(tenant, db)
    return build_success_response(message="Campaign cancelled.", data=await _one(svc, await svc.cancel(campaign_id)))


@router.delete("/campaigns/{campaign_id}", response_model=SuccessResponse[None])
async def delete_campaign(campaign_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await _svc(tenant, db).delete_campaign(campaign_id)
    return build_success_response(message="Campaign deleted.")


@router.get("/campaigns/{campaign_id}/recipients", response_model=SuccessResponse[Page])
async def campaign_recipients(
    campaign_id: uuid.UUID,
    state: Optional[Literal["pending", "sent", "delivered", "read", "failed"]] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await _svc(tenant, db).recipients(campaign_id, state, limit, offset)
    return build_success_response(
        message="Recipients retrieved.",
        data=Page(items=[RecipientRead.model_validate(r) for r in rows], total=total, limit=limit, offset=offset),
    )


# ---- Reports ----

@router.get("/reports/campaigns", response_model=SuccessResponse[dict])
async def campaign_report(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    campaigns = await _svc(tenant, db).list_campaigns()
    launched = [c for c in campaigns if c["status"] != "draft"]
    totals = {k: sum(c["stats"].get(k, 0) for c in launched) for k in ("total", "sent_total", "delivered_total", "read", "failed", "pending")}
    reached = totals["sent_total"]
    totals["delivery_rate"] = round(totals["delivered_total"] / reached, 4) if reached else 0.0
    totals["read_rate"] = round(totals["read"] / reached, 4) if reached else 0.0
    totals["campaigns"] = len(launched)
    return build_success_response(
        message="Campaign report.",
        data={"totals": totals, "campaigns": [CampaignRead.model_validate(c).model_dump(mode="json") for c in launched]},
    )


@router.get("/reports/sales", response_model=SuccessResponse[dict])
async def sales_report(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    end = date_to or business_today(tenant.business)
    start = date_from or end - timedelta(days=29)
    data = await ReportService(db, tenant.business_id).sales(start, end)
    data["currency"] = tenant.business.currency
    return build_success_response(message="Sales report.", data=data)
