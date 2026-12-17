import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import settings
from app.main import app
from app.routes import get_repository

SUB = {"endpoint": "https://push/1", "keys": {"p256dh": "pk", "auth": "ak"}, "label": "phone"}


@pytest.fixture
def client(repo):
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[auth.require_user] = lambda: "user-1"
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_vapid_public_key_is_public(monkeypatch):
    monkeypatch.setattr(settings, "vapid_public_key", "PUBKEY")

    response = TestClient(app).get("/vapid-public-key")

    assert response.status_code == 200
    assert response.json() == {"publicKey": "PUBKEY"}


def test_put_without_token_is_401(repo):
    app.dependency_overrides[get_repository] = lambda: repo
    try:
        assert TestClient(app).put("/subscriptions", json=SUB).status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_put_stores_under_token_sub(client, repo):
    assert client.put("/subscriptions", json=SUB).status_code == 204

    assert [s.user_sub for s in repo.for_user("user-1")] == ["user-1"]


def test_second_put_same_endpoint_overwrites(client, repo):
    client.put("/subscriptions", json=SUB)
    client.put("/subscriptions", json={**SUB, "label": "tablet"})

    stored = repo.all()
    assert len(stored) == 1 and stored[0].label == "tablet"


def test_delete_removes_subscription(client, repo):
    client.put("/subscriptions", json=SUB)

    response = client.request("DELETE", "/subscriptions", json={"endpoint": SUB["endpoint"]})

    assert response.status_code == 204
    assert repo.all() == []


def test_delete_unknown_endpoint_is_204(client):
    response = client.request("DELETE", "/subscriptions", json={"endpoint": "https://nope"})

    assert response.status_code == 204


def test_put_missing_keys_is_422(client):
    assert client.put("/subscriptions", json={"endpoint": "https://push/1"}).status_code == 422
