import csv
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.card import Card
from app.models.collection_entry import CollectionEntry
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.user import User
from app.schemas.collection import (
    CollectionEntryCreate,
    CollectionEntryResponse,
    CollectionValueResponse,
)

router = APIRouter(prefix="/users", tags=["collection"])


def _get_user_or_404(user_id: uuid.UUID, db: Session) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _latest_price_cents(card_id: uuid.UUID, db: Session) -> int | None:
    """Return the latest price_cents for a card, or None if no records exist."""
    record = (
        db.query(PriceRecord)
        .filter(PriceRecord.card_id == card_id)
        .order_by(desc(PriceRecord.fetched_at))
        .first()
    )
    return record.price_cents if record else None


def _build_entry_response(entry: CollectionEntry, db: Session) -> CollectionEntryResponse:
    """Build a CollectionEntryResponse with card name, set name, and latest price."""
    card = entry.card
    set_obj = card.set
    return CollectionEntryResponse(
        id=entry.id,
        user_id=entry.user_id,
        card_id=entry.card_id,
        card_name=card.name,
        set_name=set_obj.name,
        condition=entry.condition,
        quantity=entry.quantity,
        current_price_cents=_latest_price_cents(entry.card_id, db),
        added_at=entry.added_at,
    )


@router.post(
    "/{user_id}/collection",
    response_model=CollectionEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_to_collection(
    user_id: uuid.UUID,
    payload: CollectionEntryCreate,
    db: Session = Depends(get_db),
):
    """Add a card to the user's collection. Deduplicates by card_id + condition."""
    _get_user_or_404(user_id, db)

    # Verify card exists
    card = db.query(Card).filter(Card.id == payload.card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    # Check for existing entry with same user_id + card_id + condition
    existing = (
        db.query(CollectionEntry)
        .filter(
            CollectionEntry.user_id == user_id,
            CollectionEntry.card_id == payload.card_id,
            CollectionEntry.condition == payload.condition,
        )
        .first()
    )

    if existing:
        existing.quantity += payload.quantity
        db.commit()
        db.refresh(existing)
        return _build_entry_response(existing, db)

    entry = CollectionEntry(
        user_id=user_id,
        card_id=payload.card_id,
        condition=payload.condition,
        quantity=payload.quantity,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _build_entry_response(entry, db)


@router.get("/{user_id}/collection", response_model=list[CollectionEntryResponse])
def list_collection(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """List all entries in the user's collection with current values."""
    _get_user_or_404(user_id, db)

    entries = (
        db.query(CollectionEntry)
        .filter(CollectionEntry.user_id == user_id)
        .order_by(CollectionEntry.added_at)
        .all()
    )
    return [_build_entry_response(e, db) for e in entries]


@router.get("/{user_id}/collection/value", response_model=CollectionValueResponse)
def collection_value(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """Calculate total collection value = Σ(latest_price_cents × quantity)."""
    _get_user_or_404(user_id, db)

    entries = (
        db.query(CollectionEntry)
        .filter(CollectionEntry.user_id == user_id)
        .all()
    )

    total = 0
    for entry in entries:
        price = _latest_price_cents(entry.card_id, db)
        if price is not None:
            total += price * entry.quantity

    return CollectionValueResponse(total_value_cents=total, entry_count=len(entries))


@router.get("/{user_id}/collection/export")
def export_collection(user_id: uuid.UUID, db: Session = Depends(get_db)):
    """Export the user's collection as a CSV file."""
    _get_user_or_404(user_id, db)

    entries = (
        db.query(CollectionEntry)
        .filter(CollectionEntry.user_id == user_id)
        .order_by(CollectionEntry.added_at)
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["card_name", "set_name", "condition", "quantity", "current_price_cents"])

    for entry in entries:
        card = entry.card
        set_obj = card.set
        price = _latest_price_cents(entry.card_id, db)
        writer.writerow([card.name, set_obj.name, entry.condition, entry.quantity, price or ""])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=collection.csv"},
    )


@router.delete("/{user_id}/collection/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_collection(
    user_id: uuid.UUID,
    entry_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """Remove an entry from the user's collection."""
    _get_user_or_404(user_id, db)

    entry = (
        db.query(CollectionEntry)
        .filter(CollectionEntry.id == entry_id, CollectionEntry.user_id == user_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Collection entry not found")

    db.delete(entry)
    db.commit()
