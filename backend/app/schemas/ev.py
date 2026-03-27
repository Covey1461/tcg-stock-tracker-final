import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class ConfidenceLevel(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class TrajectoryDirection(str, Enum):
    rising = "rising"
    falling = "falling"
    stable = "stable"


class BuySignal(str, Enum):
    below_average = "below_average"
    above_average = "above_average"
    near_average = "near_average"


class EvResponse(BaseModel):
    ev_cents: int
    pack_price_cents: int
    ratio: float
    confidence: ConfidenceLevel
    trajectory: Optional[TrajectoryDirection] = None
    buy_signal: Optional[BuySignal] = None
    incomplete_warning: bool
    warning_message: Optional[str] = None

    model_config = {"from_attributes": True}


class EvTrendPoint(BaseModel):
    ev_cents: int
    pack_price_cents: int
    calculated_at: datetime

    model_config = {"from_attributes": True}


class EvTrendResponse(BaseModel):
    points: list[EvTrendPoint] = []


class SetRankingItem(BaseModel):
    set_id: uuid.UUID
    set_name: str
    set_code: str
    ev_cents: int
    pack_price_cents: int
    ratio: float
    is_positive_value: bool
    trajectory: Optional[TrajectoryDirection] = None

    model_config = {"from_attributes": True}


class SetRankingResponse(BaseModel):
    sets: list[SetRankingItem] = []
