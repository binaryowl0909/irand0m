import redis.asyncio as redis

from app.config import settings
from app.schemas import EventIn

_redis_client: redis.Redis | None = None


async def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def publish_event(event: EventIn) -> str:
    r = await get_redis()
    msg_id = await r.xadd(settings.stream_name, {"data": event.model_dump_json()})
    return msg_id


async def init_consumer_group() -> None:
    r = await get_redis()
    try:
        await r.xgroup_create(
            settings.stream_name, settings.consumer_group, id="0", mkstream=True
        )
    except redis.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


async def read_events(count: int = 10, block: int = 1000) -> list:
    r = await get_redis()
    return await r.xreadgroup(
        settings.consumer_group,
        settings.consumer_name,
        {settings.stream_name: ">"},
        count=count,
        block=block,
    )


async def ack_event(msg_id: str) -> None:
    r = await get_redis()
    await r.xack(settings.stream_name, settings.consumer_group, msg_id)


async def claim_pending_events(min_idle_ms: int = 30000, count: int = 10) -> list:
    """Claim pending events that have been idle for min_idle_ms."""
    r = await get_redis()
    try:
        result = await r.xautoclaim(
            settings.stream_name,
            settings.consumer_group,
            settings.consumer_name,
            min_idle_time=min_idle_ms,
            start_id="0-0",
            count=count,
        )
        # xautoclaim returns (next_start_id, messages, deleted_ids)
        return result[1] if result and result[1] else []
    except Exception:
        return []


async def get_pending_count() -> int:
    r = await get_redis()
    try:
        info = await r.xpending(settings.stream_name, settings.consumer_group)
        return info["pending"] if info else 0
    except Exception:
        return 0


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None
