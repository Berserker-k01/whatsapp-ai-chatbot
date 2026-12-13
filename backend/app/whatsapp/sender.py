"""
WhatsApp outgoing message sender.

Wraps Meta's Graph API "send message" endpoint. Every public method
here (send_text, send_image, send_document, send_audio, send_template)
takes plain arguments and returns Meta's response as a dict -- no
AI-specific types anywhere. This is deliberate: Phase 4's AI
orchestration layer will call `WhatsAppSender.send_text(to, reply)`
with a generated reply exactly the same way any other caller would,
with zero changes needed to this module.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config.settings import get_settings
from app.whatsapp.exceptions import WhatsAppAPIError

logger = logging.getLogger("app.whatsapp.sender")

settings = get_settings()

# Retry only on transient network-level failures (timeouts, connection
# errors) -- not on 4xx responses from Meta, which mean the request
# itself was invalid and retrying won't help.
_RETRYABLE_EXCEPTIONS = (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError)


def _retry_on_transient_errors():
    return retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
    )


class WhatsAppSender:
    """Sends outgoing messages via the WhatsApp Cloud API."""

    def __init__(self, phone_number_id: Optional[str] = None, access_token: Optional[str] = None) -> None:
        """Uses the business's own Meta credentials when given, else the ones from .env."""
        self._base_url = settings.whatsapp_api_base_url
        self._phone_number_id = phone_number_id or settings.whatsapp_phone_number_id
        self._access_token = access_token or settings.whatsapp_access_token

    def _messages_url(self) -> str:
        return f"{self._base_url}/{self._phone_number_id}/messages"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

    @_retry_on_transient_errors()
    async def _post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sends one request to Meta's /messages endpoint, retrying up to
        3 times (exponential backoff) on transient network errors.
        Raises WhatsAppAPIError on any non-2xx response from Meta.
        """
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(self._messages_url(), headers=self._headers(), json=payload)

        if response.is_error:
            logger.error("WhatsApp API error %s: %s", response.status_code, response.text)
            raise WhatsAppAPIError(
                message=f"WhatsApp API returned {response.status_code}.",
                details={"status_code": response.status_code, "response_body": response.text},
            )

        return response.json()

    async def send_text(self, to: str, body: str, preview_url: bool = False) -> Dict[str, Any]:
        """Sends a plain text message."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body, "preview_url": preview_url},
        }
        return await self._post(payload)

    async def send_list(
        self, to: str, body: str, button: str, section_title: str, rows: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Sends an interactive list (at most 10 rows: id, title up to 24 chars, optional description)."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "body": {"text": body[:1024]},
                "action": {
                    "button": button[:20],
                    "sections": [{"title": section_title[:24], "rows": rows[:10]}],
                },
            },
        }
        return await self._post(payload)

    async def send_image(self, to: str, media_id: Optional[str] = None, link: Optional[str] = None, caption: Optional[str] = None) -> Dict[str, Any]:
        """Sends an image, either by previously-uploaded media_id or a public link."""
        image_object = self._media_reference(media_id, link)
        if caption:
            image_object["caption"] = caption

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "image",
            "image": image_object,
        }
        return await self._post(payload)

    async def send_document(
        self,
        to: str,
        media_id: Optional[str] = None,
        link: Optional[str] = None,
        filename: Optional[str] = None,
        caption: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sends a document, either by previously-uploaded media_id or a public link."""
        document_object = self._media_reference(media_id, link)
        if filename:
            document_object["filename"] = filename
        if caption:
            document_object["caption"] = caption

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "document",
            "document": document_object,
        }
        return await self._post(payload)

    async def send_audio(self, to: str, media_id: Optional[str] = None, link: Optional[str] = None) -> Dict[str, Any]:
        """Sends an audio clip, either by previously-uploaded media_id or a public link."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "audio",
            "audio": self._media_reference(media_id, link),
        }
        return await self._post(payload)

    async def send_template(
        self,
        to: str,
        template_name: str,
        language_code: str = "en_US",
        components: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Sends a pre-approved WhatsApp message template -- required for
        business-initiated messages outside the 24-hour customer
        service window. Future-ready: not required for Phase 3's
        webhook-reply flow, but available now so Phase 4+ can send
        templated notifications without any changes here.
        """
        template_object: Dict[str, Any] = {
            "name": template_name,
            "language": {"code": language_code},
        }
        if components:
            template_object["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": template_object,
        }
        return await self._post(payload)

    @staticmethod
    def _media_reference(media_id: Optional[str], link: Optional[str]) -> Dict[str, str]:
        """
        Builds the {"id": ...} or {"link": ...} object Meta expects
        for any media message type. Exactly one of media_id/link must
        be provided.
        """
        if media_id:
            return {"id": media_id}
        if link:
            return {"link": link}
        raise WhatsAppAPIError(message="Either media_id or link must be provided to send media.")
