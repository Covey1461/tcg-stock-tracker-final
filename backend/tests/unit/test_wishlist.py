"""Unit tests for Wishlist Service endpoints."""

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
from app.models.game import Game
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.store import Store
from app.models.store_inventory import StoreInventory
from app.models.user import User
from app.models.wishlist_item import WishlistItem

from app.routers import users, wishlist

test_app = FastAPI()
test_app.include_router(users.router, prefix="/api")
test_app.include_router(wishlist.router, prefix="/api")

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
    db = next(override_get_db())
    record = PriceRecord(
        card_id=uuid.UUID(card_id),
        price_cents=price_cents,
        currency="USD",
        source="test",
    )
    db.add(record)
    db.commit()


def _seed_store_with_inventory(set_id: str, store_name: str = "Card Shop", in_stock: bool = True):
    db = next(override_get_db())
    store = Store(name=store_name, address="123 Main St")
    db.add(store)
    db.flush()
    inv = StoreInventory(
        store_id=store.id,
        set_id=uuid.UUID(set_id),
        product_format="booster",
        in_stock=in_stock,
    )
    db.add(inv)
    db.commit()
    db.refresh(store)
    return str(store.id)


# ---------------------------------------------------------------------------
# POST /api/users/{user_id}/wishlist
# ---------------------------------------------------------------------------


def test_add_card_to_wishlist():
    user = _seed_user()
    ids = _seed_game_set_card()
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"], "target_price_cents": 300},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["card_id"] == ids["card_id"]
    assert data["card_name"] == "Lightning Bolt"
    assert data["target_price_cents"] == 300
    assert data["user_id"] == user["id"]


def test_add_set_to_wishlist():
    user = _seed_user()
    ids = _seed_game_set_card()
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"set_id": ids["set_id"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["set_id"] == ids["set_id"]
    assert data["set_name"] == "Test Set"
    assert data["card_id"] is None


def test_add_both_card_and_set_to_wishlist():
    user = _seed_user()
    ids = _seed_game_set_card()
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"], "set_id": ids["set_id"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["card_id"] == ids["card_id"]
    assert data["set_id"] == ids["set_id"]


def test_add_wishlist_both_null_rejected():
    user = _seed_user()
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={},
    )
    assert resp.status_code == 422


def test_add_wishlist_nonexistent_user():
    ids = _seed_game_set_card()
    fake_id = str(uuid.uuid4())
    resp = client.post(
        f"/api/users/{fake_id}/wishlist",
        json={"card_id": ids["card_id"]},
    )
    assert resp.status_code == 404


def test_add_wishlist_nonexistent_card():
    user = _seed_user()
    fake_card = str(uuid.uuid4())
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": fake_card},
    )
    assert resp.status_code == 404


def test_add_wishlist_nonexistent_set():
    user = _seed_user()
    fake_set = str(uuid.uuid4())
    resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"set_id": fake_set},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/wishlist
# ---------------------------------------------------------------------------


def test_list_wishlist_empty():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/wishlist")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_wishlist_with_price():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_price(ids["card_id"], 1000)
    client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"]},
    )
    resp = client.get(f"/api/users/{user['id']}/wishlist")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["current_price_cents"] == 1000
    assert data[0]["card_name"] == "Lightning Bolt"


def test_list_wishlist_with_nearest_store_for_card():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_store_with_inventory(ids["set_id"], "Card Kingdom", True)
    client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"]},
    )
    resp = client.get(f"/api/users/{user['id']}/wishlist")
    data = resp.json()
    assert len(data) == 1
    assert data[0]["nearest_store"] is not None
    assert data[0]["nearest_store"]["store_name"] == "Card Kingdom"
    assert data[0]["nearest_store"]["in_stock"] is True


def test_list_wishlist_with_nearest_store_for_set():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_store_with_inventory(ids["set_id"], "Game Store", True)
    client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"set_id": ids["set_id"]},
    )
    resp = client.get(f"/api/users/{user['id']}/wishlist")
    data = resp.json()
    assert len(data) == 1
    assert data[0]["nearest_store"] is not None
    assert data[0]["nearest_store"]["store_name"] == "Game Store"


def test_list_wishlist_no_store_in_stock():
    user = _seed_user()
    ids = _seed_game_set_card()
    _seed_store_with_inventory(ids["set_id"], "Empty Store", False)
    client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"]},
    )
    resp = client.get(f"/api/users/{user['id']}/wishlist")
    data = resp.json()
    assert len(data) == 1
    assert data[0]["nearest_store"] is None


# ---------------------------------------------------------------------------
# DELETE /api/users/{user_id}/wishlist/{item_id}
# ---------------------------------------------------------------------------


def test_delete_wishlist_item():
    user = _seed_user()
    ids = _seed_game_set_card()
    add_resp = client.post(
        f"/api/users/{user['id']}/wishlist",
        json={"card_id": ids["card_id"]},
    )
    item_id = add_resp.json()["id"]
    del_resp = client.delete(f"/api/users/{user['id']}/wishlist/{item_id}")
    assert del_resp.status_code == 204

    # Verify it's gone
    list_resp = client.get(f"/api/users/{user['id']}/wishlist")
    assert list_resp.json() == []


def test_delete_nonexistent_wishlist_item():
    user = _seed_user()
    fake_id = str(uuid.uuid4())
    resp = client.delete(f"/api/users/{user['id']}/wishlist/{fake_id}")
    assert resp.status_code == 404
