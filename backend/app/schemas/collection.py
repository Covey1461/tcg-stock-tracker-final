import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CollectionEntryCreate(BaseModel):
    card_id: uuid.UUID
    condition: str = Field(..., min_length=1)
    quantity: int = Field(default=1, ge=1)


class CollectionEntryResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    card_id: uuid.UUID
    card_name: str
    set_name: str
    condition: str
    quantity: int
    current_price_cents: Optional[int] = None
    added_at: datetime

    model_config = {"from_attributes": True}


class CollectionValueResponse(BaseModel):
    total_value_cents: int
    entry_count: int
