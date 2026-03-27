import uuid

from sqlalchemy import Boolean, Column, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class NotificationPreference(Base):
    __tablename__ = "notification_preference"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("user.id"), nullable=False)
    alert_type = Column(String, nullable=False)
    enabled = Column(Boolean, nullable=False, server_default="true", default=True)
    email_enabled = Column(Boolean, nullable=False, server_default="false", default=False)
