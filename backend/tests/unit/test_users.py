"""Unit tests for User Profile Service endpoints."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.user import User  # noqa: F401 — ensure model is registered
from main import app

# ---------------------------------------------------------------------------
# Test database setup — single shared in-memory SQLite connection
# ---------------------------------------------------------------------------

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


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# POST /api/users
# ---------------------------------------------------------------------------


def test_create_user_default_role():
    resp = client.post("/api/users/", json={"display_name": "Alice"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["display_name"] == "Alice"
    assert data["role"] == "parent"
    assert "id" in data
    assert "created_at" in data


def test_create_user_child_role():
    resp = client.post("/api/users/", json={"display_name": "Bob", "role": "child"})
    assert resp.status_code == 201
    assert resp.json()["role"] == "child"


def test_create_user_invalid_role():
    resp = client.post("/api/users/", json={"display_name": "X", "role": "admin"})
    assert resp.status_code == 422


def test_create_user_empty_name():
    resp = client.post("/api/users/", json={"display_name": ""})
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/users
# ---------------------------------------------------------------------------


def test_list_users_empty():
    resp = client.get("/api/users/")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_users_returns_created():
    client.post("/api/users/", json={"display_name": "A"})
    client.post("/api/users/", json={"display_name": "B"})
    resp = client.get("/api/users/")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}
# ---------------------------------------------------------------------------


def test_get_user_by_id():
    create_resp = client.post("/api/users/", json={"display_name": "Charlie"})
    user_id = create_resp.json()["id"]
    resp = client.get(f"/api/users/{user_id}")
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "Charlie"


def test_get_user_not_found():
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/users/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/users/{user_id}/view/{target_user_id}  (parent read-only view)
# ---------------------------------------------------------------------------


def test_parent_can_view_child():
    parent = client.post("/api/users/", json={"display_name": "Parent", "role": "parent"}).json()
    child = client.post("/api/users/", json={"display_name": "Child", "role": "child"}).json()
    resp = client.get(f"/api/users/{parent['id']}/view/{child['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["display_name"] == "Child"
    assert data["collection"] == []
    assert data["wishlist"] == []


def test_child_cannot_view_parent():
    parent = client.post("/api/users/", json={"display_name": "Parent", "role": "parent"}).json()
    child = client.post("/api/users/", json={"display_name": "Child", "role": "child"}).json()
    resp = client.get(f"/api/users/{child['id']}/view/{parent['id']}")
    assert resp.status_code == 403


def test_view_nonexistent_target():
    parent = client.post("/api/users/", json={"display_name": "Parent", "role": "parent"}).json()
    fake_id = str(uuid.uuid4())
    resp = client.get(f"/api/users/{parent['id']}/view/{fake_id}")
    assert resp.status_code == 404


def test_view_nonexistent_requester():
    fake_id = str(uuid.uuid4())
    child = client.post("/api/users/", json={"display_name": "Child", "role": "child"}).json()
    resp = client.get(f"/api/users/{fake_id}/view/{child['id']}")
    assert resp.status_code == 404
