"""Unit tests for Notification Service endpoints and notification triggers."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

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
from app.models.ev_trend import EvTrend
from app.models.game import Game
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.price_record import PriceRecord
from app.models.set import Set
from app.models.store import Store
from app.models.store_inventory import StoreInventory
from app.models.user import User
from app.models.wishlist_item import WishlistItem

from app.routers import notifications, users

test_app = FastAPI()
test_app.include_router(users.router, prefix="/api")
test_app.include_router(notifications.router, prefix="/api")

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


def _get_db():
    return next(override_get_db())


def _seed_user(display_name="Tester") -> dict:
    resp = client.post("/api/users/", json={"display_name": display_name})
    return resp.json()


def _seed_game_set_card(pack_price_cents=500):
    db = _get_db()
    game = Game(name="Magic: The Gathering", code="mtg")
    db.add(game)
    db.flush()
    card_set = Set(game_id=game.id, name="Test Set", code="tst", pack_price_cents=pack_price_cents)
    db.add(card_set)
    db.flush()
    card = Card(set_id=card_set.id, name="Lightning Bolt", rarity="common")
    db.add(card)
    db.commit()
    db.refresh(game)
    db.refresh(card_set)
    db.refresh(card)
    return {"game_id": str(game.id), "set_id": str(card_set.id), "card_id": str(card.id)}


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/notifications
# ---------------------------------------------------------------------------


def test_list_notifications_empty():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/notifications")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_notifications_returns_created():
    user = _seed_user()
    db = _get_db()
    notif = Notification(
        user_id=uuid.UUID(user["id"]),
        type="stock_alert",
        payload={"card": "test"},
        delivered=True,
    )
    db.add(notif)
    db.commit()

    resp = client.get(f"/api/users/{user['id']}/notifications")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["type"] == "stock_alert"
    assert data[0]["payload"] == {"card": "test"}
    assert data[0]["delivered"] is True


def test_list_notifications_nonexistent_user():
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/users/{fake_id}/notifications")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# PUT /api/users/{user_id}/notifications/preferences
# ---------------------------------------------------------------------------


def test_upsert_preferences_create():
    user = _seed_user()
    payload = [
        {"alert_type": "stock_alert", "enabled": True, "email_enabled": True},
        {"alert_type": "price_drop", "enabled": False, "email_enabled": False},
    ]
    resp = client.put(f"/api/users/{user['id']}/notifications/preferences", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    types = {d["alert_type"]: d for d in data}
    assert types["stock_alert"]["enabled"] is True
    assert types["stock_alert"]["email_enabled"] is True
    assert types["price_drop"]["enabled"] is False


def test_upsert_preferences_update_existing():
    user = _seed_user()
    # Create
    client.put(
        f"/api/users/{user['id']}/notifications/preferences",
        json=[{"alert_type": "stock_alert", "enabled": True, "email_enabled": False}],
    )
    # Update
    resp = client.put(
        f"/api/users/{user['id']}/notifications/preferences",
        json=[{"alert_type": "stock_alert", "enabled": False, "email_enabled": True}],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["enabled"] is False
    assert data[0]["email_enabled"] is True

    # Verify only one preference exists
    get_resp = client.get(f"/api/users/{user['id']}/notifications/preferences")
    assert len(get_resp.json()) == 1


def test_upsert_preferences_nonexistent_user():
    fake_id = str(uuid.uuid4())
    resp = client.put(
        f"/api/users/{fake_id}/notifications/preferences",
        json=[{"alert_type": "stock_alert", "enabled": True, "email_enabled": False}],
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/notifications/preferences
# ---------------------------------------------------------------------------


def test_get_preferences_empty():
    user = _seed_user()
    resp = client.get(f"/api/users/{user['id']}/notifications/preferences")
    assert resp.status_code == 200
    assert resp.json() == []


def test_get_preferences_returns_set():
    user = _seed_user()
    client.put(
        f"/api/users/{user['id']}/notifications/preferences",
        json=[{"alert_type": "value_spike", "enabled": True, "email_enabled": True}],
    )
    resp = client.get(f"/api/users/{user['id']}/notifications/preferences")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["alert_type"] == "value_spike"
    assert data[0]["enabled"] is True
    assert data[0]["email_enabled"] is True


# ---------------------------------------------------------------------------
# Notification service — create_notification
# ---------------------------------------------------------------------------


def test_create_notification_basic():
    from app.services.notification_service import create_notification

    user = _seed_user()
    db = _get_db()
    notif = create_notification(
        user_id=uuid.UUID(user["id"]),
        notification_type="stock_alert",
        payload={"test": "data"},
        db=db,
    )
    assert notif.type == "stock_alert"
    assert notif.delivered is True
    assert notif.payload == {"test": "data"}


def test_create_notification_respects_disabled_preference():
    from app.services.notification_service import create_notification

    user = _seed_user()
    db = _get_db()
    # Disable stock_alert
    pref = NotificationPreference(
        user_id=uuid.UUID(user["id"]),
        alert_type="stock_alert",
        enabled=False,
        email_enabled=False,
    )
    db.add(pref)
    db.commit()

    notif = create_notification(
        user_id=uuid.UUID(user["id"]),
        notification_type="stock_alert",
        payload={"test": "data"},
        db=db,
    )
    # Notification is still created but marked delivered (silenced)
    assert notif.delivered is True


def test_create_notification_email_failure_marks_undelivered():
    from app.services.notification_service import create_notification

    user = _seed_user()
    db = _get_db()
    # Enable email for this alert type
    pref = NotificationPreference(
        user_id=uuid.UUID(user["id"]),
        alert_type="stock_alert",
        enabled=True,
        email_enabled=True,
    )
    db.add(pref)
    db.commit()

    with patch(
        "app.services.notification_service._attempt_email_delivery",
        return_value=False,
    ):
        notif = create_notification(
            user_id=uuid.UUID(user["id"]),
            notification_type="stock_alert",
            payload={"test": "data"},
            db=db,
        )
    assert notif.delivered is False


# ---------------------------------------------------------------------------
# Notification triggers
# ---------------------------------------------------------------------------


def test_check_wishlist_stock_alerts():
    from app.services.notification_triggers import check_wishlist_stock_alerts

    user = _seed_user()
    ids = _seed_game_set_card()
    db = _get_db()

    # Add card to wishlist
    wi = WishlistItem(
        user_id=uuid.UUID(user["id"]),
        card_id=uuid.UUID(ids["card_id"]),
    )
    db.add(wi)
    db.flush()

    # Add store with inventory in stock
    store = Store(name="Card Kingdom", address="123 Main St")
    db.add(store)
    db.flush()
    inv = StoreInventory(
        store_id=store.id,
        set_id=uuid.UUID(ids["set_id"]),
        product_format="booster",
        in_stock=True,
    )
    db.add(inv)
    db.commit()

    created = check_wishlist_stock_alerts(db)
    assert len(created) == 1
    assert created[0].type == "stock_alert"
    assert created[0].payload["store_name"] == "Card Kingdom"


def test_check_wishlist_price_drops():
    from app.services.notification_triggers import check_wishlist_price_drops

    user = _seed_user()
    ids = _seed_game_set_card()
    db = _get_db()

    # Add card to wishlist with target price
    wi = WishlistItem(
        user_id=uuid.UUID(user["id"]),
        card_id=uuid.UUID(ids["card_id"]),
        target_price_cents=500,
    )
    db.add(wi)
    db.flush()

    # Add a price record at or below target
    pr = PriceRecord(
        card_id=uuid.UUID(ids["card_id"]),
        price_cents=400,
        currency="USD",
        source="test",
    )
    db.add(pr)
    db.commit()

    created = check_wishlist_price_drops(db)
    assert len(created) == 1
    assert created[0].type == "price_drop"
    assert created[0].payload["current_price_cents"] == 400


def test_check_wishlist_price_drops_no_trigger_above_target():
    from app.services.notification_triggers import check_wishlist_price_drops

    user = _seed_user()
    ids = _seed_game_set_card()
    db = _get_db()

    wi = WishlistItem(
        user_id=uuid.UUID(user["id"]),
        card_id=uuid.UUID(ids["card_id"]),
        target_price_cents=500,
    )
    db.add(wi)
    db.flush()

    pr = PriceRecord(
        card_id=uuid.UUID(ids["card_id"]),
        price_cents=600,
        currency="USD",
        source="test",
    )
    db.add(pr)
    db.commit()

    created = check_wishlist_price_drops(db)
    assert len(created) == 0


def test_check_collection_value_spikes():
    from app.services.notification_triggers import check_collection_value_spikes

    user = _seed_user()
    ids = _seed_game_set_card()
    db = _get_db()

    # Add card to collection
    entry = CollectionEntry(
        user_id=uuid.UUID(user["id"]),
        card_id=uuid.UUID(ids["card_id"]),
        condition="near_mint",
        quantity=1,
    )
    db.add(entry)
    db.flush()

    now = datetime.now(timezone.utc)
    # Old price 8 days ago
    old_pr = PriceRecord(
        card_id=uuid.UUID(ids["card_id"]),
        price_cents=100,
        currency="USD",
        source="test",
        fetched_at=now - timedelta(days=8),
    )
    db.add(old_pr)
    # New price now — >20% increase
    new_pr = PriceRecord(
        card_id=uuid.UUID(ids["card_id"]),
        price_cents=150,
        currency="USD",
        source="test",
        fetched_at=now,
    )
    db.add(new_pr)
    db.commit()

    created = check_collection_value_spikes(db)
    assert len(created) == 1
    assert created[0].type == "value_spike"
    assert created[0].payload["pct_change"] == 50.0


def test_check_ev_positive_crossover():
    from app.services.notification_triggers import check_ev_positive_crossover

    user = _seed_user()
    ids = _seed_game_set_card(pack_price_cents=1000)
    db = _get_db()

    now = datetime.now(timezone.utc)
    # Previous EV below pack price
    old_trend = EvTrend(
        set_id=uuid.UUID(ids["set_id"]),
        ev_cents=800,
        pack_price_cents=1000,
        calculated_at=now - timedelta(hours=2),
    )
    db.add(old_trend)
    # Current EV at or above pack price
    new_trend = EvTrend(
        set_id=uuid.UUID(ids["set_id"]),
        ev_cents=1000,
        pack_price_cents=1000,
        calculated_at=now,
    )
    db.add(new_trend)
    db.commit()

    created = check_ev_positive_crossover(db)
    assert len(created) == 1
    assert created[0].type == "ev_positive"
    assert created[0].payload["set_name"] == "Test Set"


def test_check_ev_positive_crossover_no_trigger_when_already_above():
    from app.services.notification_triggers import check_ev_positive_crossover

    user = _seed_user()
    ids = _seed_game_set_card(pack_price_cents=1000)
    db = _get_db()

    now = datetime.now(timezone.utc)
    # Both above pack price — no crossover
    old_trend = EvTrend(
        set_id=uuid.UUID(ids["set_id"]),
        ev_cents=1100,
        pack_price_cents=1000,
        calculated_at=now - timedelta(hours=2),
    )
    db.add(old_trend)
    new_trend = EvTrend(
        set_id=uuid.UUID(ids["set_id"]),
        ev_cents=1200,
        pack_price_cents=1000,
        calculated_at=now,
    )
    db.add(new_trend)
    db.commit()

    created = check_ev_positive_crossover(db)
    assert len(created) == 0
