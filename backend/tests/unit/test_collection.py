"""Unit tests for Collection Service endpoints."""

import csv
import io
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db

# Import ALL models so Base.metadata knows about all tables
from app.models import *  # noqa: F401, F403
from app.models.card import Card
from app.models.collection_entry import CollectionEntry
from app.models.game import Game
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.user import User

# Build a fresh app for this test module to avoid cross-test interference
from app.routers import collection, users

test_app = FastAPI()
test_app.include_router(users.router, prefix="/api")
test_app.include_router(collection.router, prefix="/api")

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


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def _seed_user(display_name="Tester") -> dict:
    resp = client.post("/api/users/", json={"display_name": display_name})
    return resp.json()


def _seed_game_set_card():
    """Create a game, set, and card directly in the DB and return their IDs."""
    db = next(override_get_db())
    game = Game(name="Magic: The Gathering", code="mtg")
    db.add(game)
    db.flush()

    card_set = Set(game_id=game.id, name="Test Set", code="tst")
    db.add(card_set)
    db.flush()

    card = Card(set_id=card_set.id, name="Lightning Bolt", rarity="common")
    db.add(card)
    db.commit()
    db.refresh(game)
    db.refresh(card_set)
    db.refresh(card)
    return {"game_id": str(game.id), "set_id": str(card_set.id), "card_id": str(card.id)}


def _seed_price(card_id: str, price_cents: int = 500):
    """Insert a price record for a card."""
    db = next(override_get_db())
    record = PriceRecord(
        card_id=uuid.UUID(card_id),
        price_cents=price_cents,
        currency="USD",
        source="test",
    )
    db.add(record)
    db.commit()


# ---------------------------------------------------------------------------
# POST /api/users/{user_id}/collection
# ---------------------------------------------------------------------------


def test_add_card_to_collection():
    user = _seed_user()
    ids = _seed_game_set_card()
    resp = client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "near_mint", "quantity": 2},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["card_name"] == "Lightning Bolt"
    assert data["set_name"] == "Test Set"
    assert data["condition"] == "near_mint"
    assert data["quantity"] == 2
    assert data["user_id"] == user["id"]


def test_add_duplicate_increments_quantity():
    user = _seed_user()
    ids = _seed_game_set_card()
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint", "quantity": 1},
    )
    resp = client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint", "quantity": 3},
    )
    assert resp.status_code == 201
    assert resp.json()["quantity"] == 4


def test_add_card_different_condition_creates_new_entry():
    user = _seed_user()
    ids = _seed_game_set_card()
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint"},
    )
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "played"},
    )
    resp = client.get(f"/api/users/{user['id']}/collection")
    assert len(resp.json()) == 2


def test_add_card_nonexistent_user():
    ids = _seed_game_set_card()
    fake_id = str(uuid.uuid4())
    resp = client.post(
        f"/api/users/{fake_id}/collection",
        json={"card_id": ids["card_id"], "condition": "mint"},
    )
    assert resp.status_code == 404


def test_add_nonexistent_card():
    user = _seed_user()
    fake_card = str(uuid.uuid4())
    resp = client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": fake_card, "condition": "mint"},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/collection
# ---------------------------------------------------------------------------


def test_list_collection_empty():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/collection")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_collection_with_price():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_price(ids["card_id"], 1000)
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint"},
    )
    resp = client.get(f"/api/users/{user['id']}/collection")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["current_price_cents"] == 1000


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/collection/value
# ---------------------------------------------------------------------------


def test_collection_value_empty():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/collection/value")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_value_cents"] == 0
    assert data["entry_count"] == 0


def test_collection_value_with_entries():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_price(ids["card_id"], 500)
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint", "quantity": 3},
    )
    resp = client.get(f"/api/users/{user['id']}/collection/value")
    data = resp.json()
    assert data["total_value_cents"] == 1500
    assert data["entry_count"] == 1


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/collection/export
# ---------------------------------------------------------------------------


def test_export_collection_csv():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_price(ids["card_id"], 250)
    client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "near_mint", "quantity": 2},
    )
    resp = client.get(f"/api/users/{user['id']}/collection/export")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "content-disposition" in resp.headers

    reader = csv.reader(io.StringIO(resp.text))
    rows = list(reader)
    assert rows[0] == ["card_name", "set_name", "condition", "quantity", "current_price_cents"]
    assert rows[1][0] == "Lightning Bolt"
    assert rows[1][1] == "Test Set"
    assert rows[1][2] == "near_mint"
    assert rows[1][3] == "2"
    assert rows[1][4] == "250"


def test_export_empty_collection():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/collection/export")
    assert resp.status_code == 200
    reader = csv.reader(io.StringIO(resp.text))
    rows = list(reader)
    assert len(rows) == 1  # header only


# ---------------------------------------------------------------------------
# DELETE /api/users/{user_id}/collection/{entry_id}
# ---------------------------------------------------------------------------


def test_delete_collection_entry():
    user = _seed_user()
    ids = _seed_game_set_card()
    add_resp = client.post(
        f"/api/users/{user['id']}/collection",
        json={"card_id": ids["card_id"], "condition": "mint"},
    )
    entry_id = add_resp.json()["id"]
    del_resp = client.delete(f"/api/users/{user['id']}/collection/{entry_id}")
    assert del_resp.status_code == 204

    # Verify it's gone
    list_resp = client.get(f"/api/users/{user['id']}/collection")
    assert list_resp.json() == []


def test_delete_nonexistent_entry():
    user = _seed_user()
    fake_id = str(uuid.uuid4())
    resp = client.delete(f"/api/users/{user['id']}/collection/{fake_id}")
    assert resp.status_code == 404
