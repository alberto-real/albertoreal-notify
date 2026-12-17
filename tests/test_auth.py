import time

import pytest
from fastapi import HTTPException

from app import auth
from app.config import settings


class _FakeRequest:
    def __init__(self, headers: dict[str, str]):
        self.headers = headers


def _bearer(token: str) -> _FakeRequest:
    return _FakeRequest({"Authorization": f"Bearer {token}"})


def test_user_token_returns_sub(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(key, jwk["kid"], sub="abc")

    assert auth.require_user(_bearer(token)) == "abc"


def test_user_rejects_expired(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    now = int(time.time())
    token = make_token(key, jwk["kid"], iat=now - 600, exp=now - 300)

    with pytest.raises(HTTPException) as exc:
        auth.require_user(_bearer(token))
    assert exc.value.status_code == 401


def test_user_rejects_wrong_issuer(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(key, jwk["kid"], iss="https://evil.example.com/realms/other")

    with pytest.raises(HTTPException) as exc:
        auth.require_user(_bearer(token))
    assert exc.value.status_code == 401


def test_user_rejects_missing_header():
    with pytest.raises(HTTPException) as exc:
        auth.require_user(_FakeRequest({}))
    assert exc.value.status_code == 401


def test_user_rejects_unknown_azp(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(key, jwk["kid"], azp="some-other-client")

    with pytest.raises(HTTPException) as exc:
        auth.require_user(_bearer(token))
    assert exc.value.status_code == 401


def test_sender_accepts_service_token(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(
        key, jwk["kid"], azp="notify-sender", realm_access={"roles": ["notify:send"]}
    )

    assert auth.require_sender(_bearer(token)) is None


def test_sender_rejects_user_token(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(key, jwk["kid"], realm_access={"roles": ["notify:send"]})

    with pytest.raises(HTTPException) as exc:
        auth.require_sender(_bearer(token))
    assert exc.value.status_code in (401, 403)


def test_sender_rejects_missing_role(rsa_keypair, mock_jwks, make_token):
    key, jwk = rsa_keypair
    mock_jwks(jwk)
    token = make_token(key, jwk["kid"], azp="notify-sender", realm_access={"roles": []})

    with pytest.raises(HTTPException) as exc:
        auth.require_sender(_bearer(token))
    assert exc.value.status_code == 403


def test_auth_disabled_bypasses_checks(monkeypatch):
    monkeypatch.setattr(settings, "auth_disabled", True)

    assert auth.require_user(_FakeRequest({})) == "dev-user"
    assert auth.require_sender(_FakeRequest({})) is None
