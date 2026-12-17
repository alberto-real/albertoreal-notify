from __future__ import annotations

import time

import httpx
import jwt
from fastapi import HTTPException, Request

from app.config import settings

ISSUER = "https://auth.albertoreal.com/realms/albertoreal"
_JWKS_URL = f"{ISSUER}/protocol/openid-connect/certs"
_JWKS_CACHE_TTL_SECONDS = 300
_JWKS_MIN_REFETCH_INTERVAL_SECONDS = 30

# In-memory JWKS cache, refetched on TTL expiry or on an unknown kid
# (Keycloak key rotation), so a redeploy is never needed.
_jwks_cache: dict[str, object] = {"keys": {}, "fetched_at": 0.0}


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=401, detail="Invalid authentication token")


def _fetch_jwks() -> dict[str, dict]:
    response = httpx.get(_JWKS_URL, timeout=5.0)
    response.raise_for_status()
    keys = {key["kid"]: key for key in response.json()["keys"]}
    _jwks_cache["keys"] = keys
    _jwks_cache["fetched_at"] = time.monotonic()
    return keys


def _get_signing_key(kid: str) -> dict:
    keys: dict[str, dict] = _jwks_cache["keys"]  # type: ignore[assignment]
    age = time.monotonic() - _jwks_cache["fetched_at"]  # type: ignore[operator]
    is_stale = age > _JWKS_CACHE_TTL_SECONDS
    kid_missing = kid not in keys and age > _JWKS_MIN_REFETCH_INTERVAL_SECONDS
    if is_stale or kid_missing:
        keys = _fetch_jwks()
    if kid not in keys:
        raise _unauthorized()
    return keys[kid]


def _verify(request: Request) -> dict:
    """Return the verified claims of the request's Bearer token, or raise 401."""
    header = request.headers.get("Authorization")
    if not header or not header.startswith("Bearer "):
        raise _unauthorized()
    token = header.removeprefix("Bearer ")
    try:
        kid = jwt.get_unverified_header(token)["kid"]
        key = jwt.PyJWK.from_dict(_get_signing_key(kid)).key
        return jwt.decode(
            token,
            key=key,
            algorithms=["RS256"],
            issuer=ISSUER,
            options={"verify_aud": False},
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _unauthorized() from exc


def require_user(request: Request) -> str:
    """FastAPI dependency: returns the Keycloak `sub` of a valid user token."""
    if settings.auth_disabled:
        return "dev-user"
    claims = _verify(request)
    if claims.get("azp") not in settings.allowed_user_azp:
        raise _unauthorized()
    return claims["sub"]


def require_sender(request: Request) -> None:
    """FastAPI dependency: only a service token with the sender role passes."""
    if settings.auth_disabled:
        return
    claims = _verify(request)
    if claims.get("azp") != settings.sender_azp:
        raise _unauthorized()
    roles = claims.get("realm_access", {}).get("roles", [])
    if settings.sender_role not in roles:
        raise HTTPException(status_code=403, detail="Missing sender role")
