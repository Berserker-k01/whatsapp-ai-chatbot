"""
Tchin client (https://doc.tchin.tech): Mobile Money and crypto payments in F CFA (XOF).

- POST /payments creates a payment and returns its token; the dashboard opens Tchin's payment
  sheet with that token (the customer never leaves the page, and their number never reaches us).
- GET /payments/{token}/status is the source of truth, with the signed webhook.
- Webhooks are signed: HMAC-SHA256 with the secret key over
  "timestamp.reference.token.status.amount.net.mode", hex, refused after 10 minutes.
"""

import asyncio
import hashlib
import json
import hmac
import logging
import time
from typing import Any, Dict, Mapping, Optional

import httpx

from app.config.settings import get_settings
from app.core.exceptions import ServiceUnavailableException

logger = logging.getLogger("app.payments.tchin")

SIGNATURE_MAX_AGE_SECONDS = 600
# Tchin's limits for one payment, in F CFA.
MIN_AMOUNT = 100
MAX_AMOUNT = 500_000


class TchinError(ServiceUnavailableException):
    """Tchin refused the call or could not be reached (shown as 503 with Tchin's message)."""


def tchin_enabled() -> bool:
    settings = get_settings()
    return bool(settings.tchin_public_key and settings.tchin_private_key)


def tchin_env() -> str:
    return "live" if get_settings().tchin_env.strip().lower() == "live" else "test"


class TchinClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base = settings.tchin_api_url.rstrip("/")
        self.headers = {
            "TCHIN-PUBLIC-KEY": settings.tchin_public_key,
            "TCHIN-PRIVATE-KEY": settings.tchin_private_key,
            "Accept": "application/json",
        }

    async def _call(self, method: str, path: str, body: Optional[dict] = None) -> Dict[str, Any]:
        # Retries only what the docs allow: 429, 5xx and network drops (about 1 s then 5 s apart).
        delays = [1.0, 5.0]
        for attempt in range(len(delays) + 1):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    response = await client.request(method, f"{self.base}{path}", headers=self.headers, json=body)
            except httpx.HTTPError as exc:
                if attempt < len(delays):
                    await _sleep(delays[attempt])
                    continue
                logger.warning("Tchin unreachable on %s %s: %s", method, path, exc)
                raise TchinError(message="The payment service cannot be reached right now.") from exc
            if (response.status_code == 429 or response.status_code >= 500) and attempt < len(delays):
                retry_after = response.headers.get("Retry-After", "")
                await _sleep(float(retry_after) if retry_after.isdigit() else delays[attempt])
                continue
            try:
                data = response.json()
            except ValueError:
                data = {}
            if response.status_code >= 400 or data.get("success") is False:
                message = data.get("message") or f"HTTP {response.status_code}"
                logger.warning("Tchin refused %s %s (%s): %s", method, path, response.status_code, message)
                raise TchinError(message=f"Payment service: {message}", details={"status": response.status_code})
            return data
        raise TchinError(message="The payment service cannot be reached right now.")

    async def create_payment(
        self,
        amount: int,
        description: str,
        callback_url: Optional[str],
        return_url: Optional[str],
        cancel_url: Optional[str],
        fees_on_customer: Optional[bool],
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {"amount": int(amount), "description": description[:255], "env": tchin_env()}
        for key, value in (("callback_url", callback_url), ("return_url", return_url), ("cancel_url", cancel_url)):
            if value:
                body[key] = value
        if fees_on_customer is not None:
            body["fees_on_customer"] = fees_on_customer
        return await self._call("POST", "/payments", body)

    async def status(self, token: str) -> Dict[str, Any]:
        return await self._call("GET", f"/payments/{token}/status")



async def _sleep(seconds: float) -> None:
    await asyncio.sleep(min(max(seconds, 0.5), 30.0))


def sign(fields: Mapping[str, Any], secret: str) -> str:
    """HMAC-SHA256 (hex) of the documented fields, joined with "." and taken as received."""
    keys = ("timestamp", "reference", "token", "status", "amount", "net", "mode")
    message = ".".join("" if fields.get(k) is None else str(fields.get(k)) for k in keys)
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def verify_webhook(fields: Mapping[str, Any], signature: str, now: Optional[float] = None) -> bool:
    """True when the webhook was signed with our secret key less than 10 minutes ago."""
    secret = get_settings().tchin_private_key
    if not secret or not signature:
        return False
    signature = signature.strip()
    if signature.startswith("v1="):
        signature = signature[3:]
    try:
        timestamp = int(str(fields.get("timestamp", "")).strip())
    except ValueError:
        return False
    if abs((now if now is not None else time.time()) - timestamp) > SIGNATURE_MAX_AGE_SECONDS:
        return False
    return hmac.compare_digest(sign(fields, secret), signature.lower())


def parse_form(form: Mapping[str, Any]) -> Dict[str, Any]:
    """Turns Tchin's form fields (data[reference], data[customer][name], …) into a nested dict."""
    result: Dict[str, Any] = {}
    # Also accepts the whole payload as one JSON text in "data".
    if isinstance(form.get("data"), str):
        try:
            loaded = json.loads(form["data"])
            if isinstance(loaded, dict):
                return loaded
        except ValueError:
            pass
    for raw_key, value in form.items():
        parts = raw_key.replace("]", "").split("[")
        if parts and parts[0] == "data":
            parts = parts[1:]
        if not parts or not parts[0]:
            continue
        node = result
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value
    return result
