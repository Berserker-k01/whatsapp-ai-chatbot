"""Money helpers: rounding to each currency's minor unit (ISO 4217)."""

from decimal import ROUND_HALF_UP, Decimal

# Currencies whose minor unit is not 2 decimals. Everything else uses 2.
_ZERO_DECIMALS = {
    "BIF", "CLP", "DJF", "GNF", "ISK", "JPY", "KMF", "KRW", "PYG", "RWF",
    "UGX", "UYI", "VND", "VUV", "XAF", "XOF", "XPF",
}
_THREE_DECIMALS = {"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"}


def currency_decimals(currency: str) -> int:
    code = (currency or "").upper()
    if code in _ZERO_DECIMALS:
        return 0
    if code in _THREE_DECIMALS:
        return 3
    return 2


def round_money(value: Decimal, currency: str) -> Decimal:
    quantum = Decimal(1).scaleb(-currency_decimals(currency))
    return Decimal(value).quantize(quantum, rounding=ROUND_HALF_UP)
