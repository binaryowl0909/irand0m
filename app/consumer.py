from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Transaction
from app.schemas import EventIn

metrics = {
    "events_received": 0,
    "events_processed": 0,
    "events_failed": 0,
}


async def store_transaction(
    session: AsyncSession,
    event: EventIn,
    amount_usd: Decimal,
    exchange_rate: Decimal,
) -> bool:
    """Insert transaction. Returns True if new, False if duplicate."""
    stmt = (
        insert(Transaction)
        .values(
            id=event.id,
            user_id=event.user_id,
            original_amount=event.amount,
            currency=event.currency,
            amount_usd=amount_usd,
            exchange_rate=exchange_rate,
            timestamp=event.timestamp,
            processed_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )
    result = await session.execute(stmt)
    await session.commit()
    return result.rowcount > 0
