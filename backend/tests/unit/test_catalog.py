"""Unit tests for Set Catalog Service endpoints."""

import uuid
from datetime import date
from unittest.mock import patch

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
from app.models.product_format import ProductFormat  # noqa: F401
from app.models.set import Set  # noqa: F401
from app.models.user import User  # noqa: F401

# Build a fresh app for this test module to avoid cross-test interference
from app.routers import catalog, users

test_app = FastAPI()
test_app.include_router(users.router, prefix="/api")
test_app.include_router(catalog.router, prefix="/api")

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
POKEMON_GAME_ID = uuid.UUID("a0000000-0000-0000-0000-000000000002")
LORCANA_GAME_ID = uuid.UUID("a0000000-0000-0000-0000-000000000003")


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    # Seed games
    db = sessionmaker(bind=engine)()
    db.add(Game(id=MTG_GAME_ID, name="Magic: The Gathering", code="mtg"))
    db.add(Game(id=POKEMON_GAME_ID, name="Pokemon", code="pokemon"))
    db.add(Game(id=LORCANA_GAME_ID, name="Disney Lorcana", code="lorcana"))
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# GET /api/games
# ---------------------------------------------------------------------------


def test_list_games():
    resp = client.get("/api/games")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3
    codes = {g["code"] for g in data}
    assert codes == {"mtg", "pokemon", "lorcana"}


# ---------------------------------------------------------------------------
# GET /api/games/{game_id}/sets
# ---------------------------------------------------------------------------


def test_list_sets_empty():
    resp = client.get(f"/api/games/{MTG_GAME_ID}/sets")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_sets_returns_created():
    db = sessionmaker(bind=engine)()
    db.add(Set(
        id=uuid.uuid4(),
        game_id=MTG_GAME_ID,
        name="Bloomburrow",
        code="blb",
        release_date=date(2024, 8, 2),
        pack_price_cents=499,
    ))
    db.commit()
    db.close()

    resp = client.get(f"/api/games/{MTG_GAME_ID}/sets")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Bloomburrow"
    assert data[0]["code"] == "blb"
    assert data[0]["pack_price_cents"] == 499


def test_list_sets_game_not_found():
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/games/{fake_id}/sets")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/sets/{set_id}
# ---------------------------------------------------------------------------


def test_get_set_detail():
    db = sessionmaker(bind=engine)()
    set_id = uuid.uuid4()
    db.add(Set(
        id=set_id,
        game_id=MTG_GAME_ID,
        name="Bloomburrow",
        code="blb",
        release_date=date(2024, 8, 2),
        pack_price_cents=499,
    ))
    db.flush()

    # Add cards
    db.add(Card(id=uuid.uuid4(), set_id=set_id, name="Card A", rarity="rare", external_id="ext1"))
    db.add(Card(id=uuid.uuid4(), set_id=set_id, name="Card B", rarity="common", external_id="ext2"))
    db.add(Card(id=uuid.uuid4(), set_id=set_id, name="Card C", rarity="rare", external_id="ext3"))

    # Add product format
    db.add(ProductFormat(id=uuid.uuid4(), set_id=set_id, format_name="booster"))
    db.commit()
    db.close()

    resp = client.get(f"/api/sets/{set_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Bloomburrow"
    assert len(data["cards"]) == 3
    assert data["rarity_breakdown"] == {"rare": 2, "common": 1}
    assert len(data["product_formats"]) == 1
    assert data["product_formats"][0]["format_name"] == "booster"


def test_get_set_detail_not_found():
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/sets/{fake_id}")
    assert resp.status_code == 404


def test_get_set_detail_no_cards():
    db = sessionmaker(bind=engine)()
    set_id = uuid.uuid4()
    db.add(Set(
        id=set_id,
        game_id=MTG_GAME_ID,
        name="Empty Set",
        code="emp",
    ))
    db.commit()
    db.close()

    resp = client.get(f"/api/sets/{set_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["cards"] == []
    assert data["rarity_breakdown"] == {}
    assert data["product_formats"] == []


# ---------------------------------------------------------------------------
# POST /api/sets/sync
# ---------------------------------------------------------------------------


def test_sync_endpoint_calls_service():
    with patch("app.routers.catalog.sync_mtg_catalog") as mock_mtg, \
         patch("app.routers.catalog.sync_lorcana_catalog") as mock_lorcana:
        mock_mtg.return_value = {"sets_synced": 5, "cards_synced": 100}
        mock_lorcana.return_value = {"sets_synced": 3, "cards_synced": 50}
        resp = client.post("/api/sets/sync")
        assert resp.status_code == 200
        data = resp.json()
        assert data["mtg"]["sets_synced"] == 5
        assert data["lorcana"]["sets_synced"] == 3
        mock_mtg.assert_called_once()
        mock_lorcana.assert_called_once()
