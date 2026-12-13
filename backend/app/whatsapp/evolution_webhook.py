"""
Webhook for numbers linked by QR code: Evolution API posts every event here.

The URL carries the instance name and a per-business secret token (Evolution cannot sign
its requests), so a forged call is rejected. Processing runs in the background so Evolution
never waits for the AI or for the human-like typing pause.
"""

import hmac
import logging

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.qr_connection_service import find_business, schedule

logger = logging.getLogger("app.whatsapp.qr")

router = APIRouter(prefix="/webhook/evolution", tags=["WhatsApp Webhook"])


@router.post("/{instance}", summary="Receive events of a number linked by QR code (Evolution API)")
async def receive_evolution_event(
    instance: str, request: Request, token: str = Query(default=""), db: AsyncSession = Depends(get_db)
) -> JSONResponse:
    business = await find_business(db, instance)
    if business is None or not business.evo_token or not hmac.compare_digest(token, business.evo_token):
        logger.warning("Rejected Evolution webhook for instance %r (unknown instance or bad token).", instance)
        return JSONResponse(status_code=401, content={"success": False, "message": "Unauthorized."})
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(status_code=200, content={"success": False, "message": "Payload could not be parsed."})
    if isinstance(payload, dict):
        schedule(business.id, payload)
    return JSONResponse(status_code=200, content={"success": True, "message": "Event received."})
