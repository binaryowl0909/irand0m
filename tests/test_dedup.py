from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, func

from app.consumer import store_transaction
from app.models import Transaction
from app.schemas import EventIn


def _make_event(id: str = "evt-1", user_id: str = "user-1") -> EventIn:
    return EventIn(
        id=id,
        user_id=user_id,
        amount=Decimal("100.00"),
        currency="EUR",
        timestamp=datetime(2026, 1, 15, 12, 0, 0),
    )


async def test_insert_new_event(session):
    event = _make_event()
    result = await store_transaction(session, event, Decimal("108.00"), Decimal("1.08"))
    assert result is True

    row = await session.get(Transaction, "evt-1")
    assert row is not None
    assert row.user_id == "user-1"
    assert float(row.amount_usd) == pytest.approx(108.00)


async def test_duplicate_event_ignored(session):
    event = _make_event()
    first = await store_transaction(session, event, Decimal("108.00"), Decimal("1.08"))
    second = await store_transaction(session, event, Decimal("108.00"), Decimal("1.08"))
    assert first is True
    assert second is False

    count_result = await session.execute(select(func.count()).select_from(Transaction))
    assert count_result.scalar() == 1


async def test_different_ids_all_stored(session):
    for i in range(3):
        event = _make_event(id=f"evt-{i}", user_id="user-1")
        await store_transaction(session, event, Decimal("108.00"), Decimal("1.08"))

    count_result = await session.execute(select(func.count()).select_from(Transaction))
    assert count_result.scalar() == 3
