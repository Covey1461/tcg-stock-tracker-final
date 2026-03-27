import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.card import Card
from app.models.price_record import PriceRecord
from app.schemas.price import (
    PriceHistoryPoint,
    PriceHistoryResponse,
    PriceResponse,
)
from app.services.price_feed import STALE_THRESHOLD_HOURS, fetch_card_price

router = APIRouter(tags=["prices"])


@router.get("/cards/{card_id}/price", response_model=PriceResponse)
def get_card_price(card_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get the current price for a card with staleness indicator."""
    card = db.query(Card).filter(Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    record = fetch_card_price(card_id, db)
    if not record:
        raise HTTPException(status_code=404, detail="No price data available")

    now = datetime.now(timezone.utc)
    fetched_at = record.fetched_at
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)

    age_hours = (now - fetched_at).total_seconds() / 3600
    is_stale = age_hours > STALE_THRESHOLD_HOURS

    return PriceResponse(
        price_cents=record.price_cents,
        currency=record.currency,
        source=record.source,
        fetched_at=record.fetched_at,
        is_stale=is_stale,
        stale_hours=round(age_hours, 1) if is_stale else None,
    )


@router.get("/cards/{card_id}/price/history", response_model=PriceHistoryResponse)
def get_card_price_history(card_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get 30-day price history for a card."""
    card = db.query(Card).filter(Card.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)

    records = (
        db.query(PriceRecord)
        .filter(
            PriceRecord.card_id == card_id,
            PriceRecord.fetched_at >= cutoff,
        )
        .order_by(PriceRecord.fetched_at.asc())
        .all()
    )

    points = [
        PriceHistoryPoint(date=r.fetched_at, price_cents=r.price_cents)
        for r in records
    ]

    return PriceHistoryResponse(card_id=card_id, points=points)
