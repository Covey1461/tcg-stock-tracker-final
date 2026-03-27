import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    type: str
    payload: Optional[dict] = None
    delivered: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationPreferenceUpdate(BaseModel):
    alert_type: str
    enabled: bool = True
    email_enabled: bool = False


class NotificationPreferenceResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    alert_type: str
    enabled: bool
    email_enabled: bool

    model_config = {"from_attributes": True}
