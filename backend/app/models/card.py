import uuid

from sqlalchemy import Column, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Card(Base):
    __tablename__ = "card"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    set_id = Column(UUID(as_uuid=True), ForeignKey("set.id"), nullable=False)
    name = Column(String, nullable=False)
    rarity = Column(String, nullable=True)
    pull_rate = Column(Numeric, nullable=True)
    external_id = Column(String, nullable=True)

    set = relationship("Set", back_populates="cards")
