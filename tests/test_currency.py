from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest

from app.currency import FALLBACK_RATES, convert_to_usd


async def test_usd_to_usd_no_conversion():
    amount_usd, rate = await convert_to_usd(Decimal("100.00"), "USD")
    assert amount_usd == Decimal("100.00")
    assert rate == Decimal("1.0")


async def test_eur_to_usd_via_api():
    mock_response = AsyncMock()
    mock_response.json.return_value = {"rates": {"USD": 1.08}}
    mock_response.raise_for_status = AsyncMock()

    with patch("app.currency.httpx.AsyncClient") as mock_client:
        instance = AsyncMock()
        instance.get.return_value = mock_response
        instance.__aenter__ = AsyncMock(return_value=instance)
        instance.__aexit__ = AsyncMock(return_value=False)
        mock_client.return_value = instance

        amount_usd, rate = await convert_to_usd(Decimal("100.00"), "EUR")
        assert rate == Decimal("1.08")
        assert amount_usd == Decimal("100.00") * Decimal("1.08")


async def test_fallback_when_api_unavailable():
    with patch("app.currency.httpx.AsyncClient") as mock_client:
        instance = AsyncMock()
        instance.get.side_effect = Exception("API down")
        instance.__aenter__ = AsyncMock(return_value=instance)
        instance.__aexit__ = AsyncMock(return_value=False)
        mock_client.return_value = instance

        amount_usd, rate = await convert_to_usd(Decimal("100.00"), "EUR")
        assert rate == FALLBACK_RATES["EUR"]
        assert amount_usd == Decimal("100.00") * FALLBACK_RATES["EUR"]


async def test_unknown_currency_raises_when_api_down():
    with patch("app.currency.httpx.AsyncClient") as mock_client:
        instance = AsyncMock()
        instance.get.side_effect = Exception("API down")
        instance.__aenter__ = AsyncMock(return_value=instance)
        instance.__aexit__ = AsyncMock(return_value=False)
        mock_client.return_value = instance

        with pytest.raises(ValueError, match="Unknown currency: XYZ"):
            await convert_to_usd(Decimal("100.00"), "XYZ")
