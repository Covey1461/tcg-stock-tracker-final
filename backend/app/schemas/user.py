import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=255)
    role: Literal["parent", "child"] = "parent"


class UserResponse(BaseModel):
    id: uuid.UUID
    display_name: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}
