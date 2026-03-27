"""Unit tests for Store Inventory Service endpoints."""

import uuid
from datetime import date, datetime, timezone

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
from app.models.store import Store  # noqa: F401
from app.models.store_inventory import StoreInventory  # noqa: F401
from app.models.user import User  # noqa: F401

from app.routers import stores

test_app = FastAPI()
test_app.include_router(stores.router, prefix="/api")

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
SET_ID = uuid.UUID("b0000000-0000-0000-0000-000000000001")


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    db.add(Game(id=MTG_GAME_ID, name="Magic: The Gathering", code="mtg"))
    db.add(Set(id=SET_ID, game_id=MTG_GAME_ID, name="Bloomburrow", code="blb",
               release_date=date(2024, 8, 2), pack_price_cents=499))
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# POST /api/stores
# ---------------------------------------------------------------------------


def test_create_store_minimal():
    resp = client.post("/api/stores/", json={"name": "Card Kingdom"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Card Kingdom"
    assert data["address"] is None
    assert data["inventory_url"] is None
    assert "id" in data


def test_create_store_full():
    resp = client.post("/api/stores/", json={
        "name": "Local Game Store",
        "address": "123 Main St",
        "inventory_url": "https://example.com/inventory",
        "sync_interval_minutes": 120,
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Local Game Store"
    assert data["address"] == "123 Main St"
    assert data["inventory_url"] == "https://example.com/inventory"
    assert data["sync_interval_minutes"] == 120


def test_create_store_empty_name():
    resp = client.post("/api/stores/", json={"name": ""})
    assert resp.status_code == 422


def test_create_store_sync_interval_below_60():
    resp = client.post("/api/stores/", json={
        "name": "Bad Store",
        "sync_interval_minutes": 30,
    })
    assert resp.status_code == 422


def test_create_store_sync_interval_exactly_60():
    resp = client.post("/api/stores/", json={
        "name": "Edge Store",
        "sync_interval_minutes": 60,
    })
    assert resp.status_code == 201
    assert resp.json()["sync_interval_minutes"] == 60


# ---------------------------------------------------------------------------
# GET /api/stores
# ---------------------------------------------------------------------------


def test_list_stores_empty():
    resp = client.get("/api/stores/")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_stores_returns_created():
    client.post("/api/stores/", json={"name": "Store A"})
    client.post("/api/stores/", json={"name": "Store B"})
    resp = client.get("/api/stores/")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# ---------------------------------------------------------------------------
# PUT /api/stores/{store_id}/inventory
# ---------------------------------------------------------------------------


def test_update_inventory_creates_entries():
    store = client.post("/api/stores/", json={"name": "Test Store"}).json()
    store_id = store["id"]

    resp = client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": True},
    ])
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["set_name"] == "Bloomburrow"
    assert data[0]["product_format"] == "booster"
    assert data[0]["in_stock"] is True
    assert "updated_at" in data[0]


def test_update_inventory_upserts():
    store = client.post("/api/stores/", json={"name": "Upsert Store"}).json()
    store_id = store["id"]

    # First update
    client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": True},
    ])

    # Second update — same store+set+format, should upsert
    resp = client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": False},
    ])
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["in_stock"] is False

    # Verify only one record exists
    inv_resp = client.get(f"/api/stores/{store_id}/inventory")
    assert len(inv_resp.json()) == 1


def test_update_inventory_store_not_found():
    fake_id = str(uuid.uuid4())
    resp = client.put(f"/api/stores/{fake_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": True},
    ])
    assert resp.status_code == 404


def test_update_inventory_set_not_found():
    store = client.post("/api/stores/", json={"name": "Test Store"}).json()
    store_id = store["id"]
    fake_set_id = str(uuid.uuid4())

    resp = client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": fake_set_id, "product_format": "booster", "in_stock": True},
    ])
    assert resp.status_code == 404


def test_update_inventory_records_timestamp():
    store = client.post("/api/stores/", json={"name": "Timestamp Store"}).json()
    store_id = store["id"]

    before = datetime.now(timezone.utc)
    resp = client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": True},
    ])
    data = resp.json()
    updated_at = datetime.fromisoformat(data[0]["updated_at"])
    # The timestamp should be recent (within a few seconds)
    assert updated_at.replace(tzinfo=None) >= before.replace(tzinfo=None).replace(microsecond=0) - __import__("datetime").timedelta(seconds=5)


# ---------------------------------------------------------------------------
# GET /api/stores/{store_id}/inventory
# ---------------------------------------------------------------------------


def test_get_inventory_empty():
    store = client.post("/api/stores/", json={"name": "Empty Store"}).json()
    resp = client.get(f"/api/stores/{store['id']}/inventory")
    assert resp.status_code == 200
    assert resp.json() == []


def test_get_inventory_returns_entries():
    store = client.post("/api/stores/", json={"name": "Full Store"}).json()
    store_id = store["id"]

    client.put(f"/api/stores/{store_id}/inventory", json=[
        {"set_id": str(SET_ID), "product_format": "booster", "in_stock": True},
        {"set_id": str(SET_ID), "product_format": "bundle", "in_stock": False},
    ])

    resp = client.get(f"/api/stores/{store_id}/inventory")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    formats = {item["product_format"] for item in data}
    assert formats == {"booster", "bundle"}


def test_get_inventory_store_not_found():
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/stores/{fake_id}/inventory")
    assert resp.status_code == 404
