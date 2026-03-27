import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.card import Card
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.store import Store
from app.models.store_inventory import StoreInventory
from app.models.user import User
from app.models.wishlist_item import WishlistItem
from app.schemas.wishlist import WishlistItemCreate, WishlistItemResponse

router = APIRouter(prefix="/users", tags=["wishlist"])


def _get_user_or_404(user_id: uuid.UUID, db: Session) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _latest_price_cents(card_id: uuid.UUID, db: Session) -> int | None:
    record = (
        db.query(PriceRecord)
        .filter(PriceRecord.card_id == card_id)
        .order_by(desc(PriceRecord.fetched_at))
        .first()
    )
    return record.price_cents if record else None


def _nearest_store(set_id: uuid.UUID, db: Session) -> dict | None:
    """Find any store that has the given set in stock."""
    inv = (
        db.query(StoreInventory)
        .filter(StoreInventory.set_id == set_id, StoreInventory.in_stock.is_(True))
        .first()
    )
    if not inv:
        return None
    store = db.query(Store).filter(Store.id == inv.store_id).first()
    if not store:
        return None
    return {"store_name": store.name, "in_stock": True}


def _build_item_response(item: WishlistItem, db: Session) -> WishlistItemResponse:
    card_name = None
    set_name = None
    current_price = None
    store_info = None

    if item.card_id:
        card = item.card
        if card:
            card_name = card.name
            current_price = _latest_price_cents(item.card_id, db)
            # Look up the card's set for nearest store
            store_info = _nearest_store(card.set_id, db)

    if item.set_id:
        set_obj = item.set
        if set_obj:
            set_name = set_obj.name
            # For set-level wishlist items, look up store directly
            if not store_info:
                store_info = _nearest_store(item.set_id, db)

    return WishlistItemResponse(
        id=item.id,
        user_id=item.user_id,
        card_id=item.card_id,
        set_id=item.set_id,
        card_name=card_name,
        set_name=set_name,
        target_price_cents=item.target_price_cents,
        current_price_cents=current_price,
        nearest_store=store_info,
    )


@router.post(
    "/{user_id}/wishlist",
    response_model=WishlistItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_to_wishlist(
    user_id: uuid.UUID,
    payload: WishlistItemCreate,
    db: Session = Depends(get_db),
):
    """Add a card or set to the user's wishlist."""
    _get_user_or_404(user_id, db)

    # Verify card exists if provided
    if payload.card_id:
        card = db.query(Card).filter(Card.id == payload.card_id).first()
        if not card:
            raise HTTPException(status_code=404, detail="Card not found")

    # Verify set exists if provided
    if payload.set_id:
        set_obj = db.query(Set).filter(Set.id == payload.set_id).first()
        if not set_obj:
            raise HTTPException(status_code=404, detail="Set not found")

    item = WishlistItem(
        user_id=user_id,
        card_id=payload.card_id,
        set_id=payload.set_id,
        target_price_cents=payload.target_price_cents,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _build_item_response(item, db)


@router.get("/{user_id}/wishlist", response_model=list[WishlistItemResponse])
def list_wishlist(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """List all wishlist items with current market price and nearest store availability."""
    _get_user_or_404(user_id, db)

    items = (
        db.query(WishlistItem)
        .filter(WishlistItem.user_id == user_id)
        .all()
    )
    return [_build_item_response(item, db) for item in items]


@router.delete("/{user_id}/wishlist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_wishlist(
    user_id: uuid.UUID,
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """Remove an item from the user's wishlist."""
    _get_user_or_404(user_id, db)

    item = (
        db.query(WishlistItem)
        .filter(WishlistItem.id == item_id, WishlistItem.user_id == user_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Wishlist item not found")

    db.delete(item)
    db.commit()
