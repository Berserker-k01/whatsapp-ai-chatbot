"""
Evolution API client (unofficial WhatsApp gateway built on Baileys).

Used by the "QR code" connection mode: each business that links its phone
gets one Evolution instance. Written against Evolution API v2.3.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config.settings import get_settings
from app.core.exceptions import ServiceUnavailableException

logger = logging.getLogger("app.whatsapp.evolution")
settings = get_settings()

WEBHOOK_EVENTS = ["MESSAGES_UPSERT", "CONNECTION_UPDATE"]


class EvolutionError(ServiceUnavailableException):
    """Evolution API refused a call or could not be reached."""


def evolution_enabled() -> bool:
    return bool(settings.evolution_api_url and settings.evolution_api_key)


def jid_to_number(jid: Optional[str]) -> str:
    """'22177xxxxxxx@s.whatsapp.net' (or '…:12@s.whatsapp.net') -> '22177xxxxxxx'."""
    local = (jid or "").split("@", 1)[0]
    return local.split(":", 1)[0]


class EvolutionClient:
    def __init__(self) -> None:
        if not evolution_enabled():
            raise EvolutionError(message="The QR code connection is not configured on this platform.")
        self._base = settings.evolution_api_url.rstrip("/")
        self._headers = {"apikey": settings.evolution_api_key, "Content-Type": "application/json"}

    async def _call(self, method: str, path: str, *, json: Any = None, params: Any = None, timeout: float = 20.0) -> Any:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.request(method, f"{self._base}{path}", headers=self._headers, json=json, params=params)
        except httpx.HTTPError as exc:
            logger.error("Evolution API unreachable (%s %s): %s", method, path, exc)
            raise EvolutionError(message="The WhatsApp QR gateway cannot be reached right now.") from exc
        if response.is_error:
            logger.warning("Evolution API %s %s -> %s %s", method, path, response.status_code, response.text[:400])
            raise EvolutionError(
                message="The WhatsApp QR gateway refused the request.",
                details={"status_code": response.status_code},
            )
        return response.json() if response.content else {}

    # ---- instances ----
    async def create_instance(self, name: str, webhook_url: str) -> Dict[str, Any]:
        """Creates the instance with its webhook; the answer holds the first QR code."""
        return await self._call(
            "POST",
            "/instance/create",
            json={
                "instanceName": name,
                "qrcode": True,
                "integration": "WHATSAPP-BAILEYS",
                # Never answer groups, never look "online" all the time, never pull the whole history.
                "groupsIgnore": True,
                "alwaysOnline": False,
                "readMessages": False,
                "readStatus": False,
                "syncFullHistory": False,
                "rejectCall": False,
                "webhook": {"url": webhook_url, "byEvents": False, "base64": False, "events": WEBHOOK_EVENTS},
            },
        )

    async def connect(self, name: str) -> Dict[str, Any]:
        """A fresh QR code ({code, base64, pairingCode, count}), or the state if already linked."""
        return await self._call("GET", f"/instance/connect/{name}")

    async def state(self, name: str) -> Optional[str]:
        """'open', 'connecting' or 'close'; None when the instance does not exist."""
        try:
            data = await self._call("GET", f"/instance/connectionState/{name}")
        except EvolutionError as exc:
            if (exc.details or {}).get("status_code") == 404:
                return None
            raise
        return ((data or {}).get("instance") or {}).get("state")

    async def info(self, name: str) -> Dict[str, Any]:
        data = await self._call("GET", "/instance/fetchInstances", params={"instanceName": name})
        if isinstance(data, list):
            return data[0] if data else {}
        return data or {}

    async def logout(self, name: str) -> None:
        await self._call("DELETE", f"/instance/logout/{name}")

    async def delete(self, name: str) -> None:
        await self._call("DELETE", f"/instance/delete/{name}")

    # ---- messages ----
    async def send_text(self, name: str, number: str, text: str, typing_ms: int = 0) -> Dict[str, Any]:
        """Sends a text. typing_ms shows "typing…" to the customer for that long before the message arrives."""
        return await self._call(
            "POST",
            f"/message/sendText/{name}",
            json={"number": number, "text": text, "delay": max(0, int(typing_ms)), "linkPreview": False},
            timeout=30.0 + typing_ms / 1000,
        )

    async def mark_read(self, name: str, remote_jid: str, message_id: str) -> None:
        await self._call(
            "POST",
            f"/chat/markMessageAsRead/{name}",
            json={"readMessages": [{"remoteJid": remote_jid, "fromMe": False, "id": message_id}]},
        )

    @staticmethod
    def message_id(result: Dict[str, Any]) -> Optional[str]:
        return ((result or {}).get("key") or {}).get("id")


def qr_payload(data: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """Picks the QR image (data URL) and pairing code out of a create/connect answer."""
    qr = data.get("qrcode") if isinstance(data.get("qrcode"), dict) else data
    pairing = (qr or {}).get("pairingCode")
    return {
        "qr": (qr or {}).get("base64") or None,
        "pairing_code": pairing if pairing and pairing != "None" else None,
    }


def owner_number(info: Dict[str, Any]) -> Optional[str]:
    number = jid_to_number(info.get("ownerJid")) or (info.get("number") or "")
    return number or None


def webhook_events(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Evolution sends one event per POST; 'data' is one message, or a list for some versions."""
    data = payload.get("data")
    if isinstance(data, list):
        return [d for d in data if isinstance(d, dict)]
    return [data] if isinstance(data, dict) else []
