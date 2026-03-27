import uuid

from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class ProductFormat(Base):
    __tablename__ = "product_format"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    set_id = Column(UUID(as_uuid=True), ForeignKey("set.id"), nullable=False)
    format_name = Column(String, nullable=False)

    set = relationship("Set", back_populates="product_formats")
