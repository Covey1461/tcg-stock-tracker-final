"""Price feed service — fetches, caches, normalizes, and serves card price data.

Uses Scryfall for MTG card prices. Implements retry with exponential backoff.
"""

import json
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.card import Card
from app.models.game import Game
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.schemas.price import PriceRecordSchema

logger = logging.getLogger(__name__)

STALE_THRESHOLD_HOURS = 2
MAX_RETRIES = 3
BACKOFF_SECONDS = [1, 2, 4]


def _fetch_with_retry(
    client: httpx.Client, url: str, max_retries: int = MAX_RETRIES
) -> httpx.Response | None:
    """Fetch a URL with exponential backoff retry on failure.

    Returns the response on success, or None after all retries are exhausted.
    """
    for attempt in range(max_retries):
        try:
            resp = client.get(url)
            resp.raise_for_status()
            return resp
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            logger.warning(
                "Price feed request failed (attempt %d/%d): %s",
                attempt + 1,
                max_retries,
                exc,
            )
            if attempt < max_retries - 1:
                time.sleep(BACKOFF_SECONDS[attempt])
    return None


def parse_price_record(raw: dict) -> PriceRecordSchema:
    """Normalize a raw API response dict into a PriceRecordSchema.

    Expects a dict shaped like a Scryfall card object with price data.
    """
    prices = raw.get("prices", {})
    price_usd_str = prices.get("usd") or prices.get("usd_foil") or "0"
    price_cents = int(round(float(price_usd_str) * 100))

    timestamp_str = raw.get("fetched_at")
    if timestamp_str:
        timestamp = datetime.fromisoformat(timestamp_str)
    else:
        timestamp = datetime.now(timezone.utc)

    return PriceRecordSchema(
        card_name=raw.get("name", ""),
        set_name=raw.get("set_name", ""),
        game=raw.get("game", "mtg"),
        price_cents=price_cents,
        currency="USD",
        timestamp=timestamp,
    )


def serialize_price_record(record: PriceRecordSchema) -> str:
    """Serialize a PriceRecordSchema to a JSON string."""
    return record.model_dump_json()


def refresh_prices(
    game_code: str,
    db: Session,
    http_client: httpx.Client | None = None,
) -> dict:
    """Fetch prices for all cards in a game from Scryfall and cache in DB.

    Args:
        game_code: The game code (e.g. "mtg").
        db: SQLAlchemy session.
        http_client: Optional httpx client for testing.

    Returns:
        Summary dict with counts.
    """
    client = http_client or httpx.Client(timeout=30.0)
    own_client = http_client is None

    try:
        game = db.query(Game).filter(Game.code == game_code).first()
        if not game:
            return {"error": f"Game '{game_code}' not found"}

        cards = (
            db.query(Card)
            .join(Set, Card.set_id == Set.id)
            .filter(Set.game_id == game.id)
            .filter(Card.external_id.isnot(None))
            .all()
        )

        prices_updated = 0
        now = datetime.now(timezone.utc)

        for card in cards:
            url = f"{settings.scryfall_api_base}/cards/{card.external_id}"
            resp = _fetch_with_retry(client, url)
            if resp is None:
                logger.warning("Failed to fetch price for card %s after retries", card.id)
                continue

            data = resp.json()
            prices = data.get("prices", {})
            price_usd_str = prices.get("usd") or prices.get("usd_foil")
            if not price_usd_str:
                continue

            price_cents = int(round(float(price_usd_str) * 100))

            price_record = PriceRecord(
                id=uuid.uuid4(),
                card_id=card.id,
                price_cents=price_cents,
                currency="USD",
                source="scryfall",
                fetched_at=now,
            )
            db.add(price_record)
            prices_updated += 1

        db.commit()
        return {"game": game_code, "prices_updated": prices_updated}

    finally:
        if own_client:
            client.close()


def fetch_card_price(
    card_id: uuid.UUID,
    db: Session,
    http_client: httpx.Client | None = None,
) -> PriceRecord | None:
    """Get the latest price for a card. Returns cached if fresh, else fetches.

    Args:
        card_id: UUID of the card.
        db: SQLAlchemy session.
        http_client: Optional httpx client for testing.

    Returns:
        The latest PriceRecord, or None if unavailable.
    """
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(hours=STALE_THRESHOLD_HOURS)

    # Check cache first
    latest = (
        db.query(PriceRecord)
        .filter(PriceRecord.card_id == card_id)
        .order_by(PriceRecord.fetched_at.desc())
        .first()
    )

    if latest and latest.fetched_at >= stale_cutoff:
        return latest

    # Try to fetch fresh price
    card = db.query(Card).filter(Card.id == card_id).first()
    if not card or not card.external_id:
        return latest  # Return stale cache if available

    client = http_client or httpx.Client(timeout=30.0)
    own_client = http_client is None

    try:
        url = f"{settings.scryfall_api_base}/cards/{card.external_id}"
        resp = _fetch_with_retry(client, url)
        if resp is None:
            return latest  # Return stale cache on failure

        data = resp.json()
        prices = data.get("prices", {})
        price_usd_str = prices.get("usd") or prices.get("usd_foil")
        if not price_usd_str:
            return latest

        price_cents = int(round(float(price_usd_str) * 100))

        new_record = PriceRecord(
            id=uuid.uuid4(),
            card_id=card_id,
            price_cents=price_cents,
            currency="USD",
            source="scryfall",
            fetched_at=now,
        )
        db.add(new_record)
        db.commit()
        db.refresh(new_record)
        return new_record

    finally:
        if own_client:
            client.close()
