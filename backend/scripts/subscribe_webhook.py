"""
WABA webhook subscription utility.

Meta's post-2025 App Dashboard UI does not always automatically link
your App to your WhatsApp Business Account (WABA) for webhook
delivery -- configuring the Callback URL and toggling "Subscribed"
in the dashboard is not sufficient on its own. Without this
explicit subscription, Meta's own dashboard "Test" button will
still succeed (it POSTs directly to your URL), but real incoming
WhatsApp messages will never reach your webhook -- a confusing,
silent failure mode.

Run this script any time real messages stop arriving at your
webhook after previously working -- it's a safe, idempotent call.

Usage:
    python scripts/subscribe_webhook.py
"""

import asyncio

import httpx

from app.config.settings import get_settings


async def main() -> None:
    settings = get_settings()
    url = f"{settings.whatsapp_api_base_url}/{settings.whatsapp_business_account_id}/subscribed_apps"
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}

    async with httpx.AsyncClient() as client:
        post_response = await client.post(url, headers=headers)
        print("Subscribe POST status:", post_response.status_code)
        print("Subscribe POST response:", post_response.json())

        get_response = await client.get(url, headers=headers)
        print("\nCurrent subscribed apps (GET):", get_response.status_code)
        print(get_response.json())


if __name__ == "__main__":
    asyncio.run(main())
