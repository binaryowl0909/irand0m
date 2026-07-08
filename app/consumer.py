import asyncio
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.currency import convert_to_usd
from app.database import async_session_factory
from app.models import Transaction
from app.queue import ack_event, claim_pending_events, init_consumer_group, read_events
from app.schemas import EventIn

logger = logging.getLogger(__name__)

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


async def process_event(event: EventIn) -> bool:
    """Convert currency and store. Returns True if new, False if duplicate."""
    amount_usd, rate = await convert_to_usd(event.amount, event.currency)
    async with async_session_factory() as session:
        return await store_transaction(session, event, amount_usd, rate)


async def run_consumer() -> None:
    """Main consumer loop. Reads from Redis Stream, processes events."""
    await init_consumer_group()
    logger.info("Consumer started")

    backoff = 1
    max_backoff = 60
    loop_count = 0

    while True:
        try:
            # Every 10 iterations, retry pending (failed) events
            if loop_count % 10 == 0:
                pending = await claim_pending_events(min_idle_ms=30000, count=10)
                if pending:
                    logger.info("Retrying %d pending events", len(pending))
                    for msg_id, data in pending:
                        try:
                            event = EventIn.model_validate_json(data["data"])
                            await process_event(event)
                            await ack_event(msg_id)
                            metrics["events_processed"] += 1
                        except Exception as e:
                            logger.error("Retry failed for event: %s", e)

            loop_count += 1

            results = await read_events(count=10, block=1000)
            if not results:
                backoff = 1
                continue

            for _stream, messages in results:
                for msg_id, data in messages:
                    try:
                        event = EventIn.model_validate_json(data["data"])
                        await process_event(event)
                        await ack_event(msg_id)
                        metrics["events_processed"] += 1
                        backoff = 1
                    except Exception as e:
                        metrics["events_failed"] += 1
                        logger.error("Failed to process event %s: %s", msg_id, e)
                        await asyncio.sleep(backoff)
                        backoff = min(backoff * 2, max_backoff)

        except Exception as e:
            logger.error("Consumer error: %s", e)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, max_backoff)
