import math
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from app.consumer import metrics
from app.database import async_session_factory
from app.models import Transaction
from app.queue import get_pending_count, publish_event
from app.schemas import (
    EventIn,
    MetricsOut,
    PaginatedTransactions,
    SummaryOut,
    TransactionOut,
)

router = APIRouter()


@router.post("/events", status_code=202)
async def receive_event(event: EventIn):
    try:
        await publish_event(event)
        metrics["events_received"] += 1
        return {"status": "accepted", "id": event.id}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Queue unavailable: {e}")


@router.get("/users/{user_id}/summary", response_model=SummaryOut)
async def get_summary(user_id: str):
    async with async_session_factory() as session:
        result = await session.execute(
            select(
                func.coalesce(func.sum(Transaction.amount_usd), 0),
                func.count(Transaction.id),
            ).where(Transaction.user_id == user_id)
        )
        total_usd, count = result.one()
        return SummaryOut(
            user_id=user_id, total_usd=total_usd, transaction_count=count
        )


@router.get("/users/{user_id}/transactions", response_model=PaginatedTransactions)
async def get_transactions(
    user_id: str,
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    async with async_session_factory() as session:
        query = select(Transaction).where(Transaction.user_id == user_id)
        count_query = select(func.count()).select_from(Transaction).where(
            Transaction.user_id == user_id
        )

        if date_from:
            query = query.where(Transaction.timestamp >= date_from)
            count_query = count_query.where(Transaction.timestamp >= date_from)
        if date_to:
            query = query.where(Transaction.timestamp <= date_to)
            count_query = count_query.where(Transaction.timestamp <= date_to)

        total = (await session.execute(count_query)).scalar()

        query = (
            query.order_by(Transaction.timestamp.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
        rows = (await session.execute(query)).scalars().all()

        return PaginatedTransactions(
            items=[TransactionOut.model_validate(r) for r in rows],
            total=total,
            page=page,
            size=size,
            pages=math.ceil(total / size) if total > 0 else 0,
        )


@router.get("/metrics", response_model=MetricsOut)
async def get_metrics():
    lag = await get_pending_count()
    return MetricsOut(
        events_received=metrics["events_received"],
        events_processed=metrics["events_processed"],
        events_failed=metrics["events_failed"],
        queue_lag=lag,
    )
