import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class CollectionEntry(Base):
    __tablename__ = "collection_entry"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("user.id"), nullable=False)
    card_id = Column(UUID(as_uuid=True), ForeignKey("card.id"), nullable=False)
    condition = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False, server_default="1", default=1)
    added_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=None,
    )

    __table_args__ = (
        UniqueConstraint("user_id", "card_id", "condition", name="uq_collection_user_card_condition"),
    )

    user = relationship("User", backref="collection_entries")
    card = relationship("Card", backref="collection_entries")
