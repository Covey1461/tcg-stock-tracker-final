import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class GameResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str

    model_config = {"from_attributes": True}


class CardResponse(BaseModel):
    id: uuid.UUID
    set_id: uuid.UUID
    name: str
    rarity: Optional[str] = None
    pull_rate: Optional[Decimal] = None
    external_id: Optional[str] = None

    model_config = {"from_attributes": True}


class ProductFormatResponse(BaseModel):
    id: uuid.UUID
    set_id: uuid.UUID
    format_name: str

    model_config = {"from_attributes": True}


class SetResponse(BaseModel):
    id: uuid.UUID
    game_id: uuid.UUID
    name: str
    code: str
    release_date: Optional[date] = None
    pack_price_cents: Optional[int] = None
    last_synced_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SetDetailResponse(BaseModel):
    id: uuid.UUID
    game_id: uuid.UUID
    name: str
    code: str
    release_date: Optional[date] = None
    pack_price_cents: Optional[int] = None
    last_synced_at: Optional[datetime] = None
    cards: list[CardResponse] = []
    rarity_breakdown: dict[str, int] = {}
    product_formats: list[ProductFormatResponse] = []

    model_config = {"from_attributes": True}
