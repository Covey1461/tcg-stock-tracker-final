"""Catalog sync service — fetches set and card data from external APIs."""

import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.card import Card
from app.models.game import Game
from app.models.set import Set

SCRYFALL_SETS_URL = f"{settings.scryfall_api_base}/sets"


def _scryfall_set_cards_url(set_code: str) -> str:
    return f"{settings.scryfall_api_base}/cards/search?q=set:{set_code}&unique=cards"


def sync_mtg_catalog(db: Session, http_client: httpx.Client | None = None) -> dict:
    """Sync MTG sets and cards from Scryfall.

    Returns a summary dict with counts of sets and cards upserted.
    """
    client = http_client or httpx.Client(timeout=30.0)
    own_client = http_client is None

    try:
        mtg_game = db.query(Game).filter(Game.code == "mtg").first()
        if not mtg_game:
            return {"error": "MTG game not found in database"}

        sets_synced = 0
        cards_synced = 0

        # Fetch sets from Scryfall
        resp = client.get(SCRYFALL_SETS_URL)
        resp.raise_for_status()
        scryfall_sets = resp.json().get("data", [])

        for sf_set in scryfall_sets:
            # Only sync card-containing set types
            if sf_set.get("set_type") not in (
                "core", "expansion", "masters", "draft_innovation",
                "funny", "starter", "commander", "planechase",
            ):
                continue

            set_code = sf_set["code"]
            existing = db.query(Set).filter(
                Set.game_id == mtg_game.id, Set.code == set_code
            ).first()

            release_date = None
            if sf_set.get("released_at"):
                try:
                    release_date = datetime.strptime(sf_set["released_at"], "%Y-%m-%d").date()
                except ValueError:
                    pass

            now = datetime.now(timezone.utc)

            if existing:
                existing.name = sf_set["name"]
                existing.release_date = release_date
                existing.last_synced_at = now
            else:
                existing = Set(
                    id=uuid.uuid4(),
                    game_id=mtg_game.id,
                    name=sf_set["name"],
                    code=set_code,
                    release_date=release_date,
                    last_synced_at=now,
                )
                db.add(existing)

            db.flush()
            sets_synced += 1

            # Fetch cards for this set
            cards_synced += _sync_cards_for_set(db, client, existing, set_code)

        db.commit()
        return {"sets_synced": sets_synced, "cards_synced": cards_synced}

    finally:
        if own_client:
            client.close()


def _sync_cards_for_set(
    db: Session, client: httpx.Client, card_set: Set, set_code: str
) -> int:
    """Fetch and upsert cards for a single set from Scryfall. Returns count."""
    count = 0
    url: str | None = _scryfall_set_cards_url(set_code)

    while url:
        try:
            resp = client.get(url)
            if resp.status_code == 404:
                # No cards found for this set
                break
            resp.raise_for_status()
        except httpx.HTTPStatusError:
            break

        data = resp.json()
        for sf_card in data.get("data", []):
            external_id = sf_card.get("id", "")
            existing_card = db.query(Card).filter(
                Card.set_id == card_set.id, Card.external_id == external_id
            ).first()

            if existing_card:
                existing_card.name = sf_card.get("name", "")
                existing_card.rarity = sf_card.get("rarity")
            else:
                new_card = Card(
                    id=uuid.uuid4(),
                    set_id=card_set.id,
                    name=sf_card.get("name", ""),
                    rarity=sf_card.get("rarity"),
                    external_id=external_id,
                )
                db.add(new_card)

            count += 1

        # Handle pagination
        if data.get("has_more") and data.get("next_page"):
            url = data["next_page"]
        else:
            url = None

    db.flush()
    return count


def sync_lorcana_catalog(db: Session, http_client: httpx.Client | None = None) -> dict:
    """Sync Lorcana sets and cards from the Lorcana community API.

    Returns a summary dict with counts of sets and cards upserted.
    """
    client = http_client or httpx.Client(timeout=30.0)
    own_client = http_client is None

    try:
        lorcana_game = db.query(Game).filter(Game.code == "lorcana").first()
        if not lorcana_game:
            return {"error": "Lorcana game not found in database"}

        sets_synced = 0
        cards_synced = 0

        # Fetch all cards (the Lorcana API returns cards with set info)
        url = f"{settings.lorcana_api_base}/cards/all"
        resp = client.get(url)
        resp.raise_for_status()
        all_cards = resp.json()

        now = datetime.now(timezone.utc)

        # Group cards by set
        sets_seen: dict[str, Set] = {}

        for lrc_card in all_cards:
            set_name = lrc_card.get("Set_Name", "")
            set_num = lrc_card.get("Set_Num", "")
            if not set_name:
                continue

            # Derive a set code from the set name
            set_code = set_name.lower().replace(" ", "-").replace("'", "")[:20]

            if set_code not in sets_seen:
                existing_set = db.query(Set).filter(
                    Set.game_id == lorcana_game.id, Set.code == set_code
                ).first()

                if existing_set:
                    existing_set.name = set_name
                    existing_set.last_synced_at = now
                    sets_seen[set_code] = existing_set
                else:
                    new_set = Set(
                        id=uuid.uuid4(),
                        game_id=lorcana_game.id,
                        name=set_name,
                        code=set_code,
                        last_synced_at=now,
                    )
                    db.add(new_set)
                    db.flush()
                    sets_seen[set_code] = new_set

                sets_synced += 1

            card_set = sets_seen[set_code]
            card_name = lrc_card.get("Name", "")
            external_id = f"lorcana-{set_code}-{set_num}"
            rarity = lrc_card.get("Rarity", "").lower() or None

            existing_card = db.query(Card).filter(
                Card.set_id == card_set.id, Card.external_id == external_id
            ).first()

            if existing_card:
                existing_card.name = card_name
                existing_card.rarity = rarity
            else:
                db.add(Card(
                    id=uuid.uuid4(),
                    set_id=card_set.id,
                    name=card_name,
                    rarity=rarity,
                    external_id=external_id,
                ))

            cards_synced += 1

        db.commit()
        return {"sets_synced": sets_synced, "cards_synced": cards_synced}

    finally:
        if own_client:
            client.close()
