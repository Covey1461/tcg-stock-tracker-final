import uuid
from typing import Optional

from pydantic import BaseModel, model_validator


class WishlistItemCreate(BaseModel):
    card_id: Optional[uuid.UUID] = None
    set_id: Optional[uuid.UUID] = None
    target_price_cents: Optional[int] = None

    @model_validator(mode="after")
    def at_least_one_id(self):
        if self.card_id is None and self.set_id is None:
            raise ValueError("At least one of card_id or set_id must be provided")
        return self


class WishlistItemResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    card_id: Optional[uuid.UUID] = None
    set_id: Optional[uuid.UUID] = None
    card_name: Optional[str] = None
    set_name: Optional[str] = None
    target_price_cents: Optional[int] = None
    current_price_cents: Optional[int] = None
    nearest_store: Optional[dict] = None

    model_config = {"from_attributes": True}
