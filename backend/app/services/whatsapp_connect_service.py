"""
Meta Embedded Signup: a business connects its own WhatsApp number in one click.

The dashboard opens Meta's signup popup (Facebook JS SDK, FB.login with the
configuration META_ES_CONFIG_ID). When the customer finishes, the page gets
an authorization code plus the WABA id and phone number id they picked, and
posts them here. This service then:

1. exchanges the code for a business token (app id + WHATSAPP_APP_SECRET),
2. subscribes the Wasell app to the WABA, so its webhooks reach our one URL,
3. registers the number on the Cloud API with a PIN Wasell generates
   (skipped for coexistence: the number stays on the WhatsApp Business app),
4. reads the display number and verified name,
5. stores everything on the business, which leaves the shared number.
"""

import logging
import secrets
from typing import Any, Dict, Optional

import httpx

from app.config.settings import get_settings
from app.core.exceptions import BadRequestException, ConflictException, ServiceUnavailableException
from app.models.business import Business
from app.services.business_service import BusinessService

logger = logging.getLogger("app.whatsapp.connect")
settings = get_settings()


def embedded_signup_enabled() -> bool:
    return bool(settings.meta_app_id and settings.meta_es_config_id and settings.whatsapp_app_secret)


def _meta_error(response: httpx.Response) -> str:
    try:
        error = response.json().get("error") or {}
        return error.get("error_user_msg") or error.get("message") or response.text[:300]
    except ValueError:
        return response.text[:300]


class WhatsAppConnectService:
    def __init__(self, session) -> None:
        self.session = session
        self.base = settings.whatsapp_api_base_url

    async def _call(self, client: httpx.AsyncClient, method: str, url: str, step: str, **kwargs) -> Dict[str, Any]:
        try:
            response = await client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise ServiceUnavailableException(message=f"Meta could not be reached ({step}).") from exc
        if response.is_error:
            logger.warning("Embedded Signup step %s failed: %s %s", step, response.status_code, response.text[:500])
            raise BadRequestException(message=f"Meta refused the {step} step: {_meta_error(response)}", details={"step": step})
        return response.json()

    async def connect(
        self, business: Business, *, code: str, phone_number_id: str, waba_id: str, coexistence: bool = False
    ) -> tuple[Business, list[str]]:
        if not embedded_signup_enabled():
            raise BadRequestException(message="One-click WhatsApp connection is not configured on this platform.")
        if phone_number_id == settings.whatsapp_phone_number_id:
            raise ConflictException(message="This is the shared Wasell number.")
        if business.evo_instance:
            raise ConflictException(message="Remove the WhatsApp linked by QR code before connecting a number through Meta.")
        warnings: list[str] = []
        async with httpx.AsyncClient(timeout=20.0) as client:
            token_data = await self._call(
                client,
                "GET",
                f"{self.base}/oauth/access_token",
                "token exchange",
                params={"client_id": settings.meta_app_id, "client_secret": settings.whatsapp_app_secret, "code": code},
            )
            token = token_data.get("access_token")
            if not token:
                raise BadRequestException(message="Meta returned no access token.")
            auth = {"Authorization": f"Bearer {token}"}

            await self._call(client, "POST", f"{self.base}/{waba_id}/subscribed_apps", "webhook subscription", headers=auth)

            pin: Optional[str] = None
            if not coexistence:
                pin = f"{secrets.randbelow(10**6):06d}"
                try:
                    await self._call(
                        client,
                        "POST",
                        f"{self.base}/{phone_number_id}/register",
                        "number registration",
                        headers=auth,
                        json={"messaging_product": "whatsapp", "pin": pin},
                    )
                except BadRequestException as exc:
                    # Often means the number was already registered (e.g. connected before): keep going, but say so.
                    warnings.append(exc.message)
                    pin = None

            info: Dict[str, Any] = {}
            try:
                info = await self._call(
                    client,
                    "GET",
                    f"{self.base}/{phone_number_id}",
                    "number details",
                    headers=auth,
                    params={"fields": "display_phone_number,verified_name"},
                )
            except BadRequestException as exc:
                warnings.append(exc.message)

        fields: Dict[str, Any] = {
            "whatsapp_phone_number_id": phone_number_id,
            "whatsapp_business_account_id": waba_id,
            "whatsapp_access_token": token,
            "whatsapp_display_number": (info.get("display_phone_number") or None),
            "whatsapp_verified_name": (info.get("verified_name") or None),
        }
        if pin:
            fields["whatsapp_pin"] = pin
        business = await BusinessService(self.session).update(business, **fields)
        logger.info("Business %s connected WhatsApp number %s via Embedded Signup", business.id, phone_number_id)
        return business, warnings

    async def disconnect(self, business: Business) -> Business:
        """Back to the shared Wasell number. The number itself stays registered on Meta's side."""
        return await BusinessService(self.session).update(
            business,
            whatsapp_phone_number_id=None,
            whatsapp_business_account_id=None,
            whatsapp_access_token=None,
            whatsapp_pin=None,
        )
