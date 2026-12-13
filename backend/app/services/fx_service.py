"""
Exchange rates for showing amounts in the currency a user picks in the dashboard.

Amounts are always stored and invoiced in the business's currency; these
rates only convert what is displayed (dashboard, reports, lists), marked "≈".
Rates come from FX_RATES_URL (default: ExchangeRate-API's free endpoint,
~160 currencies, refreshed daily, no key) and are cached in memory for
FX_CACHE_HOURS. If the provider cannot be reached, the last rates are kept;
with none at all the dashboard simply shows the business currency.
"""

import asyncio
import logging
import time
from typing import Any, Dict, Optional

import httpx

from app.config.settings import get_settings

logger = logging.getLogger("app.fx")
settings = get_settings()

_cache: Optional[Dict[str, Any]] = None
_fetched_at: float = 0.0
_failed_at: float = 0.0
_lock = asyncio.Lock()
RETRY_AFTER_FAILURE = 15 * 60  # seconds


async def _fetch() -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(settings.fx_rates_url)
        response.raise_for_status()
        data = response.json()
    rates = data.get("rates") or {}
    if data.get("result", "success") != "success" or not rates:
        raise ValueError(f"Unexpected exchange-rate response: {str(data)[:200]}")
    return {
        "base": data.get("base_code") or data.get("base") or "USD",
        "rates": {code.upper(): float(value) for code, value in rates.items() if value},
        "updated_at": data.get("time_last_update_utc") or data.get("date"),
        "source": "ExchangeRate-API",
        "source_url": "https://www.exchangerate-api.com",
    }


async def get_rates() -> Optional[Dict[str, Any]]:
    """Cached rates (base currency + rate per currency code), or None if never fetched successfully."""
    global _cache, _fetched_at, _failed_at
    now = time.time()
    if _cache and now - _fetched_at < settings.fx_cache_hours * 3600:
        return _cache
    if now - _failed_at < RETRY_AFTER_FAILURE:
        return _cache
    async with _lock:
        if _cache and time.time() - _fetched_at < settings.fx_cache_hours * 3600:
            return _cache
        try:
            _cache = await _fetch()
            _fetched_at = time.time()
            logger.info("Exchange rates refreshed (%d currencies, base %s)", len(_cache["rates"]), _cache["base"])
        except Exception:
            _failed_at = time.time()
            logger.exception("Could not refresh exchange rates; keeping the previous ones")
    return _cache
