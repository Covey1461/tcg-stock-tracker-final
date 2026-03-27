"""Unit tests for Price Feed Service — models, schemas, service functions, and endpoints."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db

# Import ALL models so Base.metadata knows about all tables
from app.models.card import Card  # noqa: F401
from app.models.game import Game  # noqa: F401
from app.models.price_record import PriceRecord  # noqa: F401
from app.models.product_format import ProductFormat  # noqa: F401
from app.models.set import Set  # noqa: F401
from app.models.store import Store  # noqa: F401
from app.models.store_inventory import StoreInventory  # noqa: F401
from app.models.user import User  # noqa: F401
from app.routers import prices
from app.schemas.price import PriceRecordSchema
from app.services.price_feed import parse_price_record, serialize_price_record

test_app = FastAPI()
test_app.include_router(prices.router, prefix="/api")

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def override_get_db():
    db = sessionmaker(bind=engine)()
    try:
        yield db
    finally:
        db.close()


test_app.dependency_overrides[get_db] = override_get_db
client = TestClient(test_app)

MTG_GAME_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    db.add(Game(id=MTG_GAME_ID, name="Magic: The Gathering", code="mtg"))
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


def _seed_card(db_session, set_id=None):
    """Helper to create a set and card, returning (set_id, card_id)."""
    if set_id is None:
        set_id = uuid.uuid4()
        db_session.add(Set(
            id=set_id, game_id=MTG_GAME_ID, name="Test Set", code="tst",
        ))
        db_session.flush()
    card_id = uuid.uuid4()
    db_session.add(Card(
        id=card_id, set_id=set_id, name="Test Card",
        rarity="rare", external_id="scryfall-ext-123",
    ))
    db_session.commit()
    return set_id, card_id


# ---------------------------------------------------------------------------
# parse_price_record / serialize_price_record
# ---------------------------------------------------------------------------


class TestParseSerialize:
    def test_parse_scryfall_raw(self):
        raw = {
            "name": "Lightning Bolt",
            "set_name": "Alpha",
            "game": "mtg",
            "prices": {"usd": "1.50"},
        }
        record = parse_price_record(raw)
        assert record.card_name == "Lightning Bolt"
        assert record.set_name == "Alpha"
        assert record.game == "mtg"
        assert record.price_cents == 150
        assert record.currency == "USD"

    def test_parse_foil_fallback(self):
        raw = {
            "name": "Foil Card",
            "set_name": "Set X",
            "game": "mtg",
            "prices": {"usd": None, "usd_foil": "3.25"},
        }
        record = parse_price_record(raw)
        assert record.price_cents == 325

    def test_parse_no_price_defaults_zero(self):
        raw = {
            "name": "No Price",
            "set_name": "Set Y",
            "game": "mtg",
            "prices": {},
        }
        record = parse_price_record(raw)
        assert record.price_cents == 0

    def test_serialize_produces_json(self):
        record = PriceRecordSchema(
            card_name="Test",
            set_name="Set",
            game="mtg",
            price_cents=100,
            currency="USD",
            timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        result = serialize_price_record(record)
        parsed = json.loads(result)
        assert parsed["card_name"] == "Test"
        assert parsed["price_cents"] == 100

    def test_round_trip(self):
        raw = {
            "name": "Round Trip Card",
            "set_name": "RT Set",
            "game": "mtg",
            "prices": {"usd": "5.99"},
            "fetched_at": "2024-06-15T12:00:00+00:00",
        }
        parsed1 = parse_price_record(raw)
        serialized = serialize_price_record(parsed1)
        # Deserialize back to dict and re-parse
        intermediate = json.loads(serialized)
        # Build a raw-like dict from the serialized form
        raw2 = {
            "name": intermediate["card_name"],
            "set_name": intermediate["set_name"],
            "game": intermediate["game"],
            "prices": {"usd": str(intermediate["price_cents"] / 100)},
            "fetched_at": intermediate["timestamp"],
        }
        parsed2 = parse_price_record(raw2)
        assert parsed1.card_name == parsed2.card_name
        assert parsed1.set_name == parsed2.set_name
        assert parsed1.game == parsed2.game
        assert parsed1.price_cents == parsed2.price_cents
        assert parsed1.currency == parsed2.currency


# ---------------------------------------------------------------------------
# GET /api/cards/{card_id}/price
# ---------------------------------------------------------------------------


class TestGetCardPrice:
    def test_card_not_found(self):
        resp = client.get(f"/api/cards/{uuid.uuid4()}/price")
        assert resp.status_code == 404

    def test_no_price_data(self):
        db = sessionmaker(bind=engine)()
        _, card_id = _seed_card(db)
        db.close()

        with patch("app.routers.prices.fetch_card_price", return_value=None):
            resp = client.get(f"/api/cards/{card_id}/price")
            assert resp.status_code == 404

    def test_fresh_price(self):
        db = sessionmaker(bind=engine)()
        _, card_id = _seed_card(db)
        db.close()

        now = datetime.now(timezone.utc)
        mock_record = MagicMock()
        mock_record.price_cents = 250
        mock_record.currency = "USD"
        mock_record.source = "scryfall"
        mock_record.fetched_at = now

        with patch("app.routers.prices.fetch_card_price") as mock_fetch:
            mock_fetch.return_value = mock_record
            resp = client.get(f"/api/cards/{card_id}/price")
            assert resp.status_code == 200
            data = resp.json()
            assert data["price_cents"] == 250
            assert data["currency"] == "USD"
            assert data["source"] == "scryfall"
            assert data["is_stale"] is False
            assert data["stale_hours"] is None

    def test_stale_price(self):
        db = sessionmaker(bind=engine)()
        _, card_id = _seed_card(db)
        db.close()

        old_time = datetime.now(timezone.utc) - timedelta(hours=5)
        mock_record = MagicMock()
        mock_record.price_cents = 100
        mock_record.currency = "USD"
        mock_record.source = "scryfall"
        mock_record.fetched_at = old_time

        with patch("app.routers.prices.fetch_card_price") as mock_fetch:
            mock_fetch.return_value = mock_record
            resp = client.get(f"/api/cards/{card_id}/price")
            assert resp.status_code == 200
            data = resp.json()
            assert data["is_stale"] is True
            assert data["stale_hours"] is not None
            assert data["stale_hours"] >= 4.0


# ---------------------------------------------------------------------------
# GET /api/cards/{card_id}/price/history
# ---------------------------------------------------------------------------


class TestGetCardPriceHistory:
    def test_card_not_found(self):
        resp = client.get(f"/api/cards/{uuid.uuid4()}/price/history")
        assert resp.status_code == 404

    def test_empty_history(self):
        db = sessionmaker(bind=engine)()
        _, card_id = _seed_card(db)
        db.close()

        resp = client.get(f"/api/cards/{card_id}/price/history")
        assert resp.status_code == 200
        data = resp.json()
        assert data["card_id"] == str(card_id)
        assert data["points"] == []

    def test_returns_30_day_history(self):
        db = sessionmaker(bind=engine)()
        _, card_id = _seed_card(db)
        now = datetime.now(timezone.utc)

        # Add records: some within 30 days, one outside
        for days_ago in [1, 10, 25, 35]:
            db.add(PriceRecord(
                id=uuid.uuid4(), card_id=card_id,
                price_cents=100 + days_ago,
                currency="USD", source="scryfall",
                fetched_at=now - timedelta(days=days_ago),
            ))
        db.commit()
        db.close()

        resp = client.get(f"/api/cards/{card_id}/price/history")
        assert resp.status_code == 200
        data = resp.json()
        # Should only include records within 30 days (days_ago: 1, 10, 25)
        assert len(data["points"]) == 3
        # Verify ascending order
        prices = [p["price_cents"] for p in data["points"]]
        assert prices == sorted(prices, reverse=True)  # higher days_ago = higher price, sorted by date asc means descending price
