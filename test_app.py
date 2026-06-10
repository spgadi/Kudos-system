"""
test_app.py — Unit tests for Kudos System API
Run with: python -m pytest test_app.py -v
"""
import pytest
import json
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

from app import app, init_db, DATABASE

TEST_DB = "test_kudos.db"


@pytest.fixture(autouse=True)
def setup_db(monkeypatch, tmp_path):
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr("app.DATABASE", db_path)
    with app.app_context():
        init_db()
    yield


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret"
    with app.test_client() as c:
        yield c


def login(client, username="alice", password="password123"):
    return client.post("/api/auth/login",
        data=json.dumps({"username": username, "password": password}),
        content_type="application/json")


# ── AUTH TESTS ────────────────────────────────────────────────────────────────

def test_login_success(client):
    res = login(client)
    assert res.status_code == 200
    data = json.loads(res.data)
    assert data["username"] == "alice"


def test_login_wrong_password(client):
    res = login(client, password="wrong")
    assert res.status_code == 401


def test_login_unknown_user(client):
    res = login(client, username="nobody")
    assert res.status_code == 401


def test_me_unauthenticated(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_logout(client):
    login(client)
    res = client.post("/api/auth/logout")
    assert res.status_code == 200


# ── KUDOS SUBMISSION TESTS ────────────────────────────────────────────────────

def test_submit_kudos_success(client):
    login(client)
    res = client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "Great work!"}),
        content_type="application/json")
    assert res.status_code == 201
    data = json.loads(res.data)
    assert data["sender"] == "alice"
    assert data["recipient"] == "bob"


def test_submit_kudos_self(client):
    login(client)
    # alice is user id 1
    res = client.post("/api/kudos",
        data=json.dumps({"recipient_id": 1, "message": "I'm great!"}),
        content_type="application/json")
    assert res.status_code == 422
    assert json.loads(res.data)["code"] == "SELF_KUDOS"


def test_submit_kudos_empty_message(client):
    login(client)
    res = client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": ""}),
        content_type="application/json")
    assert res.status_code == 422


def test_submit_kudos_message_too_long(client):
    login(client)
    res = client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "x" * 501}),
        content_type="application/json")
    assert res.status_code == 422


def test_submit_kudos_duplicate_blocked(client):
    login(client)
    payload = {"recipient_id": 2, "message": "Duplicate test"}
    client.post("/api/kudos", data=json.dumps(payload), content_type="application/json")
    res = client.post("/api/kudos", data=json.dumps(payload), content_type="application/json")
    assert res.status_code == 429
    assert json.loads(res.data)["code"] == "DUPLICATE"


def test_submit_kudos_unauthenticated(client):
    res = client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "Hi"}),
        content_type="application/json")
    assert res.status_code == 401


# ── FEED TESTS ────────────────────────────────────────────────────────────────

def test_get_feed(client):
    login(client)
    client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "Feed test"}),
        content_type="application/json")
    res = client.get("/api/kudos")
    assert res.status_code == 200
    data = json.loads(res.data)
    assert "kudos" in data
    assert len(data["kudos"]) >= 1


# ── ADMIN TESTS ───────────────────────────────────────────────────────────────

def test_admin_route_blocked_for_normal_user(client):
    login(client)
    res = client.get("/api/admin/kudos")
    assert res.status_code == 403


def test_admin_can_access_admin_route(client):
    login(client, username="admin", password="admin123")
    res = client.get("/api/admin/kudos")
    assert res.status_code == 200


def test_admin_can_hide_kudos(client):
    # Submit a kudos as alice
    login(client)
    client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "To be hidden"}),
        content_type="application/json")

    # Login as admin and hide it
    client.post("/api/auth/logout")
    login(client, username="admin", password="admin123")
    res = client.patch("/api/admin/kudos/1",
        data=json.dumps({"is_visible": False, "reason_for_moderation": "Test"}),
        content_type="application/json")
    assert res.status_code == 200

    # Confirm it's not on the public feed
    res = client.get("/api/kudos")
    feed = json.loads(res.data)
    visible_ids = [k["id"] for k in feed["kudos"]]
    assert 1 not in visible_ids


def test_admin_can_delete_kudos(client):
    login(client)
    client.post("/api/kudos",
        data=json.dumps({"recipient_id": 2, "message": "To be deleted"}),
        content_type="application/json")

    client.post("/api/auth/logout")
    login(client, username="admin", password="admin123")
    res = client.delete("/api/admin/kudos/1")
    assert res.status_code == 200
