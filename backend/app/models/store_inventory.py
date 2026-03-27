import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class StoreInventory(Base):
    __tablename__ = "store_inventory"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    store_id = Column(UUID(as_uuid=True), ForeignKey("store.id"), nullable=False)
    set_id = Column(UUID(as_uuid=True), ForeignKey("set.id"), nullable=False)
    product_format = Column(String, nullable=True)
    in_stock = Column(Boolean, nullable=False, server_default="true")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=None,
    )

    store = relationship("Store", back_populates="inventory_items")
    set = relationship("Set")
