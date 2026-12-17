"""Shared pytest fixtures for JWT-based auth tests."""

import base64
import os
import time

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import auth
from app.db import init_db
from app.repository import SubscriptionRepository


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


@pytest.fixture
def rsa_keypair():
    """A (private_key, jwk) pair standing in for a Keycloak signing key; kid is "test-kid"."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private_key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "kid": "test-kid",
        "use": "sig",
        "alg": "RS256",
        "n": _b64url_uint(numbers.n),
        "e": _b64url_uint(numbers.e),
    }
    return private_key, jwk


@pytest.fixture(autouse=True)
def _reset_jwks_cache():
    auth._jwks_cache["keys"] = {}
    auth._jwks_cache["fetched_at"] = 0.0


@pytest.fixture
def mock_jwks(monkeypatch):
    def _install(jwk: dict) -> None:
        class _FakeResponse:
            def raise_for_status(self) -> None:
                pass

            def json(self) -> dict:
                return {"keys": [jwk]}

        monkeypatch.setattr(auth.httpx, "get", lambda url, timeout=5.0: _FakeResponse())

    return _install


@pytest.fixture
def make_token():
    def _make(private_key, kid: str, **claim_overrides) -> str:
        now = int(time.time())
        claims = {
            "iss": auth.ISSUER,
            "azp": "portfolio-spa-prod",
            "sub": "user-1",
            "iat": now,
            "exp": now + 300,
            **claim_overrides,
        }
        return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": kid})

    return _make


@pytest.fixture
def repo() -> SubscriptionRepository:
    """A repository on a throwaway Postgres, emptied before each test."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL (e.g. postgresql://postgres:test@localhost:55432/postgres)")
    init_db(url)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("TRUNCATE subscriptions")
    return SubscriptionRepository(url)
