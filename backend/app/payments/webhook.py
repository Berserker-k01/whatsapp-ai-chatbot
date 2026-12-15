"""
Tchin webhook: POST /webhook/tchin, form-encoded (data[reference], data[status], …).

Only signed calls are processed (HMAC-SHA256 with our secret key, less than 10 minutes old).
Any 2xx stops Tchin's retries, so an error while crediting answers 500 to get the call again;
crediting is idempotent, so duplicates and replays change nothing.
"""

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.payments.tchin import parse_form, verify_webhook
from app.services.credit_purchase_service import CreditPurchaseService

logger = logging.getLogger("app.payments.webhook")

router = APIRouter(prefix="/webhook", tags=["Payments Webhook"])


@router.post("/tchin", summary="Receive Tchin payment notifications")
async def receive_tchin(request: Request, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    try:
        if request.headers.get("content-type", "").startswith("application/json"):
            body = await request.json()
            fields = body.get("data", body) if isinstance(body, dict) else {}
        else:
            fields = parse_form(await request.form())
    except Exception:
        return JSONResponse(status_code=400, content={"success": False, "message": "Payload could not be parsed."})
    if not isinstance(fields, dict):
        return JSONResponse(status_code=400, content={"success": False, "message": "Payload could not be parsed."})

    if "timestamp" not in fields and request.headers.get("Tchin-Timestamp"):
        fields["timestamp"] = request.headers["Tchin-Timestamp"]
    signature = str(fields.get("signature") or request.headers.get("Tchin-Signature") or "")
    if not verify_webhook(fields, signature):
        logger.warning("Rejected a Tchin webhook with a missing, wrong or expired signature.")
        return JSONResponse(status_code=401, content={"success": False, "message": "Invalid signature."})

    try:
        await CreditPurchaseService(db).handle_webhook(fields)
    except Exception:
        logger.exception("Tchin webhook for %s could not be processed; Tchin will retry.", fields.get("reference"))
        return JSONResponse(status_code=500, content={"success": False, "message": "Not processed, retry later."})
    return JSONResponse(status_code=200, content={"success": True, "message": "Received."})
