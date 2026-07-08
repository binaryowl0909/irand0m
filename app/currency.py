from decimal import Decimal

import httpx

from app.config import settings

FALLBACK_RATES: dict[str, Decimal] = {
    "USD": Decimal("1.0"),
    "EUR": Decimal("1.08"),
    "GBP": Decimal("1.27"),
    "JPY": Decimal("0.0067"),
    "UAH": Decimal("0.024"),
    "CAD": Decimal("0.74"),
    "CHF": Decimal("1.13"),
    "AUD": Decimal("0.65"),
    "PLN": Decimal("0.25"),
}


async def get_exchange_rate(currency: str) -> Decimal:
    if currency == "USD":
        return Decimal("1.0")

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                settings.currency_api_url,
                params={"from": currency, "to": "USD", "amount": 1},
                timeout=5.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return Decimal(str(data["rates"]["USD"]))
    except Exception:
        if currency in FALLBACK_RATES:
            return FALLBACK_RATES[currency]
        raise ValueError(f"Unknown currency: {currency}")


async def convert_to_usd(amount: Decimal, currency: str) -> tuple[Decimal, Decimal]:
    rate = await get_exchange_rate(currency)
    return amount * rate, rate
