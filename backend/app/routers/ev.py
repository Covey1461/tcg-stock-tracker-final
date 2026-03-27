import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.ev_trend import EvTrend
from app.models.game import Game
from app.models.set import Set
from app.schemas.ev import (
    EvResponse,
    EvTrendPoint,
    EvTrendResponse,
    SetRankingItem,
    SetRankingResponse,
)
from app.services.ev_service import (
    compute_best_time_to_buy,
    compute_trajectory,
    recalculate_ev,
)

router = APIRouter(tags=["ev"])


@router.get("/sets/{set_id}/ev", response_model=EvResponse)
def get_set_ev(set_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get current EV, pack price, ratio, confidence, trajectory, buy signal."""
    card_set = db.query(Set).filter(Set.id == set_id).first()
    if not card_set:
        raise HTTPException(status_code=404, detail="Set not found")

    result = recalculate_ev(set_id, db)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    ev_cents = result["ev_cents"]
    pack_price_cents = result["pack_price_cents"]

    # Compute ratio (handle division by zero)
    ratio = ev_cents / pack_price_cents if pack_price_cents > 0 else 0.0

    trajectory = compute_trajectory(set_id, db)
    buy_signal = compute_best_time_to_buy(set_id, db)

    return EvResponse(
        ev_cents=ev_cents,
        pack_price_cents=pack_price_cents,
        ratio=round(ratio, 4),
        confidence=result["confidence"],
        trajectory=trajectory,
        buy_signal=buy_signal,
        incomplete_warning=result["incomplete_warning"],
        warning_message=result.get("warning_message"),
    )


@router.get("/sets/{set_id}/ev/trend", response_model=EvTrendResponse)
def get_set_ev_trend(set_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get EV trend time series (last 30+ days)."""
    card_set = db.query(Set).filter(Set.id == set_id).first()
    if not card_set:
        raise HTTPException(status_code=404, detail="Set not found")

    trends = (
        db.query(EvTrend)
        .filter(EvTrend.set_id == set_id)
        .order_by(EvTrend.calculated_at.asc())
        .all()
    )

    points = [
        EvTrendPoint(
            ev_cents=t.ev_cents,
            pack_price_cents=t.pack_price_cents,
            calculated_at=t.calculated_at,
        )
        for t in trends
    ]

    return EvTrendResponse(points=points)


@router.get("/games/{game_id}/sets/ranking", response_model=SetRankingResponse)
def get_sets_ranking(
    game_id: uuid.UUID,
    max_pack_price_cents: Optional[int] = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    """Rank sets by EV-to-pack-price ratio descending, with optional budget filter."""
    game = db.query(Game).filter(Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")

    sets_query = db.query(Set).filter(Set.game_id == game_id)

    if max_pack_price_cents is not None:
        sets_query = sets_query.filter(
            Set.pack_price_cents.isnot(None),
            Set.pack_price_cents <= max_pack_price_cents,
        )

    sets = sets_query.all()

    ranking_items: list[SetRankingItem] = []

    for card_set in sets:
        # Get the latest EV trend point for this set
        latest_trend = (
            db.query(EvTrend)
            .filter(EvTrend.set_id == card_set.id)
            .order_by(EvTrend.calculated_at.desc())
            .first()
        )

        if latest_trend is None:
            continue

        ev_cents = latest_trend.ev_cents
        pack_price_cents = latest_trend.pack_price_cents

        ratio = ev_cents / pack_price_cents if pack_price_cents > 0 else 0.0

        trajectory = compute_trajectory(card_set.id, db)

        ranking_items.append(
            SetRankingItem(
                set_id=card_set.id,
                set_name=card_set.name,
                set_code=card_set.code,
                ev_cents=ev_cents,
                pack_price_cents=pack_price_cents,
                ratio=round(ratio, 4),
                is_positive_value=ratio > 1.0,
                trajectory=trajectory,
            )
        )

    # Sort by ratio descending
    ranking_items.sort(key=lambda x: x.ratio, reverse=True)

    return SetRankingResponse(sets=ranking_items)
