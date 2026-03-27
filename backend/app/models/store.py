import uuid

from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Store(Base):
    __tablename__ = "store"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    address = Column(Text, nullable=True)
    inventory_url = Column(String, nullable=True)
    sync_interval_minutes = Column(Integer, nullable=True, server_default="60")

    inventory_items = relationship("StoreInventory", back_populates="store", lazy="selectin")
