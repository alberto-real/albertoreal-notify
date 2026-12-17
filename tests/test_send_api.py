import pytest
from fastapi.testclient import TestClient

from app import auth
from app.main import app
from app.models import PushKeys, SubscriptionIn
from app.routes import get_push, get_repository
from tests.test_push_sender import FakePush

BODY = {"title": "Hola", "body": "b", "target": {"all": True}}


@pytest.fixture
def push():
    return FakePush()


@pytest.fixture
def client(repo, push):
    repo.upsert("user-a", SubscriptionIn(endpoint="a1", keys=PushKeys(p256dh="p", auth="a")))
    repo.upsert("user-b", SubscriptionIn(endpoint="b1", keys=PushKeys(p256dh="p", auth="a")))
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_push] = lambda: push
    app.dependency_overrides[auth.require_sender] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_send_requires_sender_token(repo, push):
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_push] = lambda: push
    try:
        response = TestClient(app).post("/notifications", json=BODY)
    finally:
        app.dependency_overrides.clear()

    assert response.status_code in (401, 403)
    assert push.calls == []


def test_send_with_user_token_is_rejected(rsa_keypair, mock_jwks, make_token, repo, push):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_push] = lambda: push
    try:
        token = make_token(key, jwk["kid"], realm_access={"roles": ["notify:send"]})
        response = TestClient(app).post(
            "/notifications", json=BODY, headers={"Authorization": f"Bearer {token}"}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code in (401, 403)


def test_send_to_user_only_reaches_that_user(client, push):
    response = client.post("/notifications", json={**BODY, "target": {"user": "user-a"}})

    assert response.json() == {"sent": 1, "pruned": 0, "failed": 0}
    assert push.calls == ["a1"]


def test_send_all_reaches_everyone(client, push):
    response = client.post("/notifications", json=BODY)

    assert response.json() == {"sent": 2, "pruned": 0, "failed": 0}
    assert sorted(push.calls) == ["a1", "b1"]


def test_send_to_user_without_subscriptions_is_200_with_zeroes(client):
    response = client.post("/notifications", json={**BODY, "target": {"user": "nobody"}})

    assert response.status_code == 200
    assert response.json() == {"sent": 0, "pruned": 0, "failed": 0}


@pytest.mark.parametrize(
    "body",
    [
        {**BODY, "title": ""},
        {**BODY, "target": {"user": "user-a", "all": True}},
        {**BODY, "target": {}},
    ],
)
def test_invalid_bodies_are_422(client, body):
    assert client.post("/notifications", json=body).status_code == 422
