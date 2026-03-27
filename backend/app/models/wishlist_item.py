import uuid

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class WishlistItem(Base):
    __tablename__ = "wishlist_item"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("user.id"), nullable=False)
    card_id = Column(UUID(as_uuid=True), ForeignKey("card.id"), nullable=True)
    set_id = Column(UUID(as_uuid=True), ForeignKey("set.id"), nullable=True)
    target_price_cents = Column(Integer, nullable=True)

    user = relationship("User", backref="wishlist_items")
    card = relationship("Card", backref="wishlist_items")
    set = relationship("Set", backref="wishlist_items")
