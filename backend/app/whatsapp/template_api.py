"""
Meta template management (WhatsApp Business Account endpoints).

Templates are created and reviewed per WhatsApp Business Account
(WABA), not per phone number: POST/GET /{waba_id}/message_templates.
"""

import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config.settings import get_settings
from app.whatsapp.exceptions import WhatsAppAPIError

logger = logging.getLogger("app.whatsapp.templates")
settings = get_settings()

PLACEHOLDER = re.compile(r"\{\{\s*(\d+)\s*\}\}")


def placeholder_count(text: str) -> int:
    numbers = [int(n) for n in PLACEHOLDER.findall(text or "")]
    return max(numbers) if numbers else 0


def _meta_error(response: httpx.Response) -> WhatsAppAPIError:
    try:
        error = response.json().get("error", {})
        detail = error.get("error_user_msg") or error.get("message") or response.text
    except ValueError:
        detail = response.text
    logger.error("Meta template API error %s: %s", response.status_code, response.text)
    return WhatsAppAPIError(message=f"Meta: {detail}"[:300], details={"status_code": response.status_code})


class TemplateAPI:
    def __init__(self, waba_id: Optional[str], access_token: Optional[str]) -> None:
        self._waba_id = waba_id or getattr(settings, "whatsapp_business_account_id", "") or ""
        self._token = access_token or settings.whatsapp_access_token
        if not self._waba_id:
            raise WhatsAppAPIError(message="Set the WhatsApp Business Account ID in Settings first.")
        self._url = f"{settings.whatsapp_api_base_url}/{self._waba_id}/message_templates"
        self._headers = {"Authorization": f"Bearer {self._token}"}

    async def create(self, name: str, language: str, category: str, body: str, header: Optional[str], footer: Optional[str]) -> Dict[str, Any]:
        components: List[Dict[str, Any]] = []
        if header:
            components.append({"type": "HEADER", "format": "TEXT", "text": header})
        body_component: Dict[str, Any] = {"type": "BODY", "text": body}
        count = placeholder_count(body)
        if count:
            # Meta rejects templates with variables but no sample values.
            body_component["example"] = {"body_text": [[f"Sample {i}" for i in range(1, count + 1)]]}
        components.append(body_component)
        if footer:
            components.append({"type": "FOOTER", "text": footer})
        payload = {"name": name, "language": language, "category": category, "components": components}
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(self._url, headers=self._headers, json=payload)
        if response.is_error:
            raise _meta_error(response)
        return response.json()

    async def list(self) -> List[Dict[str, Any]]:
        params = {"fields": "id,name,language,status,category,components,rejected_reason", "limit": 200}
        out: List[Dict[str, Any]] = []
        url: Optional[str] = self._url
        async with httpx.AsyncClient(timeout=20.0) as client:
            while url and len(out) < 2000:
                response = await client.get(url, headers=self._headers, params=params)
                if response.is_error:
                    raise _meta_error(response)
                data = response.json()
                out.extend(data.get("data", []))
                url = (data.get("paging") or {}).get("next")
                params = None  # the "next" URL already carries them
        return out
