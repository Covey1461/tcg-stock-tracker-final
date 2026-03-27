import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.card import Card
from app.models.game import Game
from app.models.set import Set
from app.schemas.catalog import (
    CardResponse,
    GameResponse,
    ProductFormatResponse,
    SetDetailResponse,
    SetResponse,
)
from app.services.catalog_sync import sync_lorcana_catalog, sync_mtg_catalog

router = APIRouter(tags=["catalog"])


@router.get("/games", response_model=list[GameResponse])
def list_games(db: Session = Depends(get_db)):
    """List all supported games."""
    return db.query(Game).order_by(Game.name).all()


@router.get("/games/{game_id}/sets", response_model=list[SetResponse])
def list_sets_for_game(game_id: uuid.UUID, db: Session = Depends(get_db)):
    """List sets for a specific game."""
    game = db.query(Game).filter(Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    sets = db.query(Set).filter(Set.game_id == game_id).order_by(Set.release_date.desc().nullslast()).all()
    return sets


@router.get("/sets/{set_id}", response_model=SetDetailResponse)
def get_set_detail(set_id: uuid.UUID, db: Session = Depends(get_db)):
    """Get set detail with card list, rarity breakdown, and product formats."""
    card_set = db.query(Set).filter(Set.id == set_id).first()
    if not card_set:
        raise HTTPException(status_code=404, detail="Set not found")

    # Build rarity breakdown
    rarity_counts: dict[str, int] = {}
    for card in card_set.cards:
        rarity = card.rarity or "unknown"
        rarity_counts[rarity] = rarity_counts.get(rarity, 0) + 1

    return SetDetailResponse(
        id=card_set.id,
        game_id=card_set.game_id,
        name=card_set.name,
        code=card_set.code,
        release_date=card_set.release_date,
        pack_price_cents=card_set.pack_price_cents,
        last_synced_at=card_set.last_synced_at,
        cards=[CardResponse.model_validate(c) for c in card_set.cards],
        rarity_breakdown=rarity_counts,
        product_formats=[ProductFormatResponse.model_validate(pf) for pf in card_set.product_formats],
    )


@router.post("/sets/sync")
def trigger_catalog_sync(db: Session = Depends(get_db)):
    """Trigger a catalog sync from external APIs (Scryfall for MTG, Lorcana API for Lorcana)."""
    mtg_result = sync_mtg_catalog(db)
    lorcana_result = sync_lorcana_catalog(db)
    return {"mtg": mtg_result, "lorcana": lorcana_result}
