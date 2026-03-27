import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class EvTrend(Base):
    __tablename__ = "ev_trend"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    set_id = Column(UUID(as_uuid=True), ForeignKey("set.id"), nullable=False)
    ev_cents = Column(Integer, nullable=False)
    pack_price_cents = Column(Integer, nullable=False)
    calculated_at = Column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    set = relationship("Set", backref="ev_trends")
