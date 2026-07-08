from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class EventIn(BaseModel):
    id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    amount: Decimal
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    timestamp: datetime


class TransactionOut(BaseModel):
    id: str
    user_id: str
    original_amount: Decimal
    currency: str
    amount_usd: Decimal
    exchange_rate: Decimal
    timestamp: datetime
    processed_at: datetime

    model_config = {"from_attributes": True}


class SummaryOut(BaseModel):
    user_id: str
    total_usd: Decimal
    transaction_count: int


class PaginatedTransactions(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    size: int
    pages: int


class MetricsOut(BaseModel):
    events_received: int
    events_processed: int
    events_failed: int
    queue_lag: int
