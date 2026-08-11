"""
WhatsApp webhook routes.

Exposes exactly the two endpoints Meta requires:
  GET  /webhook -- one-time verification handshake
  POST /webhook -- every subsequent event delivery (messages, statuses)

Kept intentionally thin: signature verification and parsing are
delegated to app.whatsapp.auth / app.whatsapp.receiver, so this file
only handles HTTP-level concerns (reading the request, returning the
right response).
"""

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.db.session import get_db
from app.whatsapp.auth import verify_meta_signature, verify_webhook_handshake
from app.whatsapp.constants import HUB_CHALLENGE_PARAM, HUB_MODE_PARAM, HUB_VERIFY_TOKEN_PARAM, META_SIGNATURE_HEADER
from app.whatsapp.exceptions import SignatureVerificationError
from app.whatsapp.receiver import WhatsAppReceiver

logger = logging.getLogger("app.whatsapp.webhook")
settings = get_settings()

router = APIRouter(prefix="/webhook", tags=["WhatsApp Webhook"])


@router.get(
    "",
    response_class=PlainTextResponse,
    summary="Verify the WhatsApp webhook (Meta calls this once during setup)",
)
async def verify_webhook(request: Request) -> PlainTextResponse:
    """
    Handles Meta's one-time GET verification handshake.

    Meta's dashboard sends dotted query parameter names
    (hub.mode, hub.verify_token, hub.challenge), which aren't valid
    Python identifiers -- so they're read directly from
    request.query_params rather than as typed FastAPI parameters.

    On success, Meta requires the raw challenge value echoed back as
    plain text with a 200 status -- not wrapped in our usual JSON
    response envelope.
    """
    mode = request.query_params.get(HUB_MODE_PARAM)
    token = request.query_params.get(HUB_VERIFY_TOKEN_PARAM)
    challenge = request.query_params.get(HUB_CHALLENGE_PARAM)

    verified_challenge = verify_webhook_handshake(
        mode=mode,
        token=token,
        challenge=challenge,
        expected_verify_token=settings.whatsapp_verify_token,
    )
    return PlainTextResponse(content=verified_challenge, status_code=200)


@router.post(
    "",
    summary="Receive WhatsApp events (messages, statuses)",
)
async def receive_webhook(request: Request, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """
    Receives every WhatsApp webhook delivery.

    Verifies the request's signature against the raw body first
    (before any JSON parsing), so a forged/tampered payload is
    rejected outright. Beyond that, this endpoint always returns 200
    -- even if something internally fails while processing a message
    -- because Meta aggressively retries non-2xx responses, and a
    single malformed message should never trigger a retry storm.
    Errors are logged for engineers instead.
    """
    raw_body = await request.body()
    signature_header_value = request.headers.get(META_SIGNATURE_HEADER)

    try:
        verify_meta_signature(
            raw_body=raw_body,
            signature_header_value=signature_header_value,
            app_secret=settings.whatsapp_app_secret,
        )
    except SignatureVerificationError:
        # Signature failures are a genuine security rejection -- these
        # do NOT get the "always return 200" treatment above.
        raise

    try:
        payload = await request.json()
    except Exception:
        logger.warning("Received webhook POST with unparseable JSON body.")
        return JSONResponse(status_code=200, content={"success": False, "message": "Payload could not be parsed."})

    try:
        receiver = WhatsAppReceiver(db)
        await receiver.process_webhook_payload(payload)
    except Exception:
        logger.exception("Unhandled error while processing webhook payload.")

    return JSONResponse(status_code=200, content={"success": True, "message": "Event received."})
