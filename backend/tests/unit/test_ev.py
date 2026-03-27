"""Unit tests for EV Analysis Service — service functions and endpoints."""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db

# Import ALL models so Base.metadata knows about all tables
from app.models.card import Card  # noqa: F401
from app.models.ev_trend import EvTrend  # noqa: F401
from app.models.game import Game  # noqa: F401
from app.models.price_record import PriceRecord  # noqa: F401
from app.models.product_format import ProductFormat  # noqa: F401
from app.models.set import Set  # noqa: F401
from app.models.store import Store  # noqa: F401
from app.models.store_inventory import StoreInventory  # noqa: F401
from app.models.user import User  # noqa: F401
from app.routers import ev
from app.services.ev_service import (
    compute_best_time_to_buy,
    compute_trajectory,
    recalculate_ev,
)

test_app = FastAPI()
test_app.include_router(ev.router, prefix="/api")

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


def _get_db():
    return sessionmaker(bind=engine)()


def _seed_set(db, pack_price_cents=500, set_id=None):
    if set_id is None:
        set_id = uuid.uuid4()
    db.add(Set(
        id=set_id, game_id=MTG_GAME_ID, name="Test Set", code="tst",
        pack_price_cents=pack_price_cents,
    ))
    db.commit()
    return set_id


def _seed_card(db, set_id, name="Card", pull_rate=None, price_cents=None, fetched_at=None):
    card_id = uuid.uuid4()
    db.add(Card(
        id=card_id, set_id=set_id, name=name,
        rarity="rare", pull_rate=pull_rate,
    ))
    db.flush()
    if price_cents is not None:
        now = fetched_at or datetime.now(timezone.utc)
        db.add(PriceRecord(
            id=uuid.uuid4(), card_id=card_id,
            price_cents=price_cents, currency="USD",
            source="scryfall", fetched_at=now,
        ))
    db.commit()
    return card_id


# ---------------------------------------------------------------------------
# recalculate_ev
# ---------------------------------------------------------------------------


class TestRecalculateEv:
    def test_basic_ev_calculation(self):
        db = _get_db()
        set_id = _seed_set(db, pack_price_cents=500)
        # Card A: price=1000, pull_rate=0.1 → contribution=100
        # Card B: price=500, pull_rate=0.5 → contribution=250
        _seed_card(db, set_id, "Card A", pull_rate=Decimal("0.1"), price_cents=1000)
        _seed_card(db, set_id, "Card B", pull_rate=Decimal("0.5"), price_cents=500)

        result = recalculate_ev(set_id, db)
        assert result["ev_cents"] == 350  # 100 + 250
        assert result["pack_price_cents"] == 500
        db.close()

    def test_set_not_found(self):
        db = _get_db()
        result = recalculate_ev(uuid.uuid4(), db)
        assert "error" in result
        db.close()

    def test_no_cards(self):
        db = _get_db()
        set_id = _seed_set(db)
        result = recalculate_ev(set_id, db)
        assert "error" in result
        db.close()

    def test_records_ev_trend(self):
        db = _get_db()
        set_id = _seed_set(db, pack_price_cents=400)
        _seed_card(db, set_id, "Card", pull_rate=Decimal("0.5"), price_cents=200)

        recalculate_ev(set_id, db)

        trend = db.query(EvTrend).filter(EvTrend.set_id == set_id).first()
        assert trend is not None
        assert trend.ev_cents == 100  # 200 * 0.5
        assert trend.pack_price_cents == 400
        db.close()

    def test_confidence_high_when_fresh(self):
        db = _get_db()
        set_id = _seed_set(db)
        _seed_card(db, set_id, "Card", pull_rate=Decimal("0.5"), price_cents=100,
                   fetched_at=datetime.now(timezone.utc))

        result = recalculate_ev(set_id, db)
        assert result["confidence"] == "high"
        db.close()

    def test_confidence_medium_when_old(self):
        db = _get_db()
        set_id = _seed_set(db)
        _seed_card(db, set_id, "Card", pull_rate=Decimal("0.5"), price_cents=100,
                   fetched_at=datetime.now(timezone.utc) - timedelta(hours=5))

        result = recalculate_ev(set_id, db)
        assert result["confidence"] == "medium"
        db.close()

    def test_confidence_low_when_very_old(self):
        db = _get_db()
        set_id = _seed_set(db)
        _seed_card(db, set_id, "Card", pull_rate=Decimal("0.5"), price_cents=100,
                   fetched_at=datetime.now(timezone.utc) - timedelta(hours=48))

        result = recalculate_ev(set_id, db)
        assert result["confidence"] == "low"
        db.close()

    def test_incomplete_warning_when_many_missing(self):
        db = _get_db()
        set_id = _seed_set(db)
        # 5 cards total, 3 without price → 60% missing → warning
        _seed_card(db, set_id, "Card1", pull_rate=Decimal("0.1"), price_cents=100)
        _seed_card(db, set_id, "Card2", pull_rate=Decimal("0.1"), price_cents=200)
        _seed_card(db, set_id, "Card3", pull_rate=Decimal("0.1"))  # no price
        _seed_card(db, set_id, "Card4", pull_rate=Decimal("0.1"))  # no price
        _seed_card(db, set_id, "Card5", pull_rate=Decimal("0.1"))  # no price

        result = recalculate_ev(set_id, db)
        assert result["incomplete_warning"] is True
        assert result["warning_message"] is not None
        db.close()

    def test_no_warning_when_enough_prices(self):
        db = _get_db()
        set_id = _seed_set(db)
        # 5 cards, 4 with price → 20% missing → no warning (threshold is >20%)
        _seed_card(db, set_id, "Card1", pull_rate=Decimal("0.1"), price_cents=100)
        _seed_card(db, set_id, "Card2", pull_rate=Decimal("0.1"), price_cents=200)
        _seed_card(db, set_id, "Card3", pull_rate=Decimal("0.1"), price_cents=300)
        _seed_card(db, set_id, "Card4", pull_rate=Decimal("0.1"), price_cents=400)
        _seed_card(db, set_id, "Card5", pull_rate=Decimal("0.1"))  # no price

        result = recalculate_ev(set_id, db)
        assert result["incomplete_warning"] is False
        db.close()

    def test_cards_without_pull_rate_excluded_from_ev(self):
        db = _get_db()
        set_id = _seed_set(db)
        _seed_card(db, set_id, "Card1", pull_rate=Decimal("0.5"), price_cents=200)
        _seed_card(db, set_id, "Card2", pull_rate=None, price_cents=1000)  # no pull_rate

        result = recalculate_ev(set_id, db)
        assert result["ev_cents"] == 100  # only Card1 contributes
        db.close()


# ---------------------------------------------------------------------------
# compute_trajectory
# ---------------------------------------------------------------------------


class TestComputeTrajectory:
    def test_rising_trajectory(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        # Create trend data spanning 10 days, rising
        for i in range(10):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=100 + i * 20,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.commit()

        result = compute_trajectory(set_id, db)
        assert result == "rising"
        db.close()

    def test_falling_trajectory(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(10):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=300 - i * 20,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.commit()

        result = compute_trajectory(set_id, db)
        assert result == "falling"
        db.close()

    def test_stable_trajectory(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(10):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=200,  # constant
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.commit()

        result = compute_trajectory(set_id, db)
        assert result == "stable"
        db.close()

    def test_suppressed_when_insufficient_data(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        # Only 3 days of data
        for i in range(3):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=100 + i * 50,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=3 - i),
            ))
        db.commit()

        result = compute_trajectory(set_id, db)
        assert result is None
        db.close()

    def test_no_data_returns_none(self):
        db = _get_db()
        set_id = _seed_set(db)
        result = compute_trajectory(set_id, db)
        assert result is None
        db.close()


# ---------------------------------------------------------------------------
# compute_best_time_to_buy
# ---------------------------------------------------------------------------


class TestComputeBestTimeToBuy:
    def test_below_average(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        # Historical values: 500, 500, 500, 500, 500, 500, 500, 500, 500, then current=100
        for i in range(9):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=500,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.add(EvTrend(
            id=uuid.uuid4(), set_id=set_id,
            ev_cents=100,
            pack_price_cents=500,
            calculated_at=now,
        ))
        db.commit()

        result = compute_best_time_to_buy(set_id, db)
        assert result == "below_average"
        db.close()

    def test_above_average(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(9):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=100,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.add(EvTrend(
            id=uuid.uuid4(), set_id=set_id,
            ev_cents=500,
            pack_price_cents=500,
            calculated_at=now,
        ))
        db.commit()

        result = compute_best_time_to_buy(set_id, db)
        assert result == "above_average"
        db.close()

    def test_near_average(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(10):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=200,  # all same → stdev=0, current=mean
                pack_price_cents=500,
                calculated_at=now - timedelta(days=10 - i),
            ))
        db.commit()

        result = compute_best_time_to_buy(set_id, db)
        assert result == "near_average"
        db.close()

    def test_suppressed_when_insufficient_data(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(3):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=200,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=3 - i),
            ))
        db.commit()

        result = compute_best_time_to_buy(set_id, db)
        assert result is None
        db.close()


# ---------------------------------------------------------------------------
# EV Endpoints
# ---------------------------------------------------------------------------


class TestGetSetEv:
    def test_set_not_found(self):
        resp = client.get(f"/api/sets/{uuid.uuid4()}/ev")
        assert resp.status_code == 404

    def test_returns_ev_response(self):
        db = _get_db()
        set_id = _seed_set(db, pack_price_cents=400)
        _seed_card(db, set_id, "Card A", pull_rate=Decimal("0.5"), price_cents=200)
        db.close()

        resp = client.get(f"/api/sets/{set_id}/ev")
        assert resp.status_code == 200
        data = resp.json()
        assert data["ev_cents"] == 100
        assert data["pack_price_cents"] == 400
        assert data["ratio"] == 0.25
        assert data["confidence"] in ("high", "medium", "low")
        assert "incomplete_warning" in data

    def test_ratio_zero_when_no_pack_price(self):
        db = _get_db()
        set_id = _seed_set(db, pack_price_cents=0)
        _seed_card(db, set_id, "Card", pull_rate=Decimal("0.5"), price_cents=200)
        db.close()

        resp = client.get(f"/api/sets/{set_id}/ev")
        assert resp.status_code == 200
        data = resp.json()
        assert data["ratio"] == 0.0


class TestGetSetEvTrend:
    def test_set_not_found(self):
        resp = client.get(f"/api/sets/{uuid.uuid4()}/ev/trend")
        assert resp.status_code == 404

    def test_returns_trend_points(self):
        db = _get_db()
        set_id = _seed_set(db)
        now = datetime.now(timezone.utc)
        for i in range(5):
            db.add(EvTrend(
                id=uuid.uuid4(), set_id=set_id,
                ev_cents=100 + i * 10,
                pack_price_cents=500,
                calculated_at=now - timedelta(days=5 - i),
            ))
        db.commit()
        db.close()

        resp = client.get(f"/api/sets/{set_id}/ev/trend")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["points"]) == 5

    def test_empty_trend(self):
        db = _get_db()
        set_id = _seed_set(db)
        db.close()

        resp = client.get(f"/api/sets/{set_id}/ev/trend")
        assert resp.status_code == 200
        data = resp.json()
        assert data["points"] == []


class TestGetSetsRanking:
    def test_game_not_found(self):
        resp = client.get(f"/api/games/{uuid.uuid4()}/sets/ranking")
        assert resp.status_code == 404

    def test_ranking_sorted_by_ratio(self):
        db = _get_db()
        now = datetime.now(timezone.utc)

        set_a = _seed_set(db, pack_price_cents=500, set_id=uuid.uuid4())
        set_b = _seed_set(db, pack_price_cents=300, set_id=uuid.uuid4())

        # Set A: EV=200, ratio=0.4
        db.add(EvTrend(id=uuid.uuid4(), set_id=set_a, ev_cents=200,
                       pack_price_cents=500, calculated_at=now))
        # Set B: EV=250, ratio=0.833
        db.add(EvTrend(id=uuid.uuid4(), set_id=set_b, ev_cents=250,
                       pack_price_cents=300, calculated_at=now))
        db.commit()
        db.close()

        resp = client.get(f"/api/games/{MTG_GAME_ID}/sets/ranking")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["sets"]) == 2
        # Set B should be first (higher ratio)
        assert data["sets"][0]["ratio"] > data["sets"][1]["ratio"]

    def test_positive_value_flag(self):
        db = _get_db()
        now = datetime.now(timezone.utc)
        set_id = _seed_set(db, pack_price_cents=100)
        db.add(EvTrend(id=uuid.uuid4(), set_id=set_id, ev_cents=200,
                       pack_price_cents=100, calculated_at=now))
        db.commit()
        db.close()

        resp = client.get(f"/api/games/{MTG_GAME_ID}/sets/ranking")
        data = resp.json()
        assert data["sets"][0]["is_positive_value"] is True

    def test_budget_filter(self):
        db = _get_db()
        now = datetime.now(timezone.utc)

        set_cheap = uuid.uuid4()
        set_expensive = uuid.uuid4()
        _seed_set(db, pack_price_cents=200, set_id=set_cheap)
        _seed_set(db, pack_price_cents=800, set_id=set_expensive)

        db.add(EvTrend(id=uuid.uuid4(), set_id=set_cheap, ev_cents=100,
                       pack_price_cents=200, calculated_at=now))
        db.add(EvTrend(id=uuid.uuid4(), set_id=set_expensive, ev_cents=400,
                       pack_price_cents=800, calculated_at=now))
        db.commit()
        db.close()

        resp = client.get(f"/api/games/{MTG_GAME_ID}/sets/ranking?max_pack_price_cents=500")
        data = resp.json()
        assert len(data["sets"]) == 1
        assert data["sets"][0]["pack_price_cents"] == 200
