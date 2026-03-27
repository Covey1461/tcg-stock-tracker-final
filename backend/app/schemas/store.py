import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class StoreCreate(BaseModel):
    name: str = Field(..., min_length=1)
    address: Optional[str] = None
    inventory_url: Optional[str] = None
    sync_interval_minutes: Optional[int] = Field(default=None, ge=60)


class StoreResponse(BaseModel):
    id: uuid.UUID
    name: str
    address: Optional[str] = None
    inventory_url: Optional[str] = None
    sync_interval_minutes: Optional[int] = None

    model_config = {"from_attributes": True}


class InventoryUpdate(BaseModel):
    set_id: uuid.UUID
    product_format: str
    in_stock: bool = True


class InventoryResponse(BaseModel):
    id: uuid.UUID
    store_id: uuid.UUID
    set_id: uuid.UUID
    product_format: Optional[str] = None
    in_stock: bool
    updated_at: datetime
    set_name: str

    model_config = {"from_attributes": True}
