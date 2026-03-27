import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class PriceRecordSchema(BaseModel):
    """Normalized internal format for a price record."""

    card_name: str
    set_name: str
    game: str
    price_cents: int
    currency: str = "USD"
    timestamp: datetime

    model_config = {"from_attributes": True}


class PriceResponse(BaseModel):
    """Response for a single card's current price."""

    price_cents: int
    currency: str
    source: str
    fetched_at: datetime
    is_stale: bool
    stale_hours: Optional[float] = None

    model_config = {"from_attributes": True}


class PriceHistoryPoint(BaseModel):
    """A single data point in a price history."""

    date: datetime
    price_cents: int


class PriceHistoryResponse(BaseModel):
    """Response for a card's price history."""

    card_id: uuid.UUID
    points: list[PriceHistoryPoint] = []
