import uuid
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Set(Base):
    __tablename__ = "set"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_id = Column(UUID(as_uuid=True), ForeignKey("game.id"), nullable=False)
    name = Column(String, nullable=False)
    code = Column(String, nullable=False)
    release_date = Column(Date, nullable=True)
    pack_price_cents = Column(Integer, nullable=True)
    last_synced_at = Column(DateTime, nullable=True)

    game = relationship("Game", backref="sets")
    cards = relationship("Card", back_populates="set", lazy="selectin")
    product_formats = relationship("ProductFormat", back_populates="set", lazy="selectin")
