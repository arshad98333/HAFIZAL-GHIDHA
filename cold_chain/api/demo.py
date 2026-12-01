"""Short-lived visitor credentials, separate from the server's shared access token."""

import hashlib
import hmac
import secrets
import time

import jwt
from fastapi import HTTPException

from cold_chain.api.auth0 import Principal, unauthorized

ISSUER = "hafizal-ghidha-demo"
AUDIENCE = "hafizal-ghidha-api"
LIFETIME = 3600
PERMISSIONS = frozenset({"ask:compliance", "explain:scenarios", "export:reports"})


def enabled(settings) -> bool:
    return settings.auth_mode == "legacy" and settings.public_demo_enabled and bool(settings.access_token)


def signing_key(settings) -> bytes:
    return hmac.digest(settings.access_token.get_secret_value().encode(), b"demo-session-v1", hashlib.sha256)


def verify(settings, token: str) -> Principal:
    if not enabled(settings):
        raise unauthorized()
    try:
        claims = jwt.decode(
            token,
            signing_key(settings),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["sub", "iss", "aud", "iat", "exp"]},
        )
        subject = claims["sub"]
        if not isinstance(subject, str) or not subject.startswith("demo:") or len(subject) != 48:
            raise ValueError("Invalid visitor identity")
        if claims["exp"] - claims["iat"] != LIFETIME:
            raise ValueError("Invalid lifetime")
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise unauthorized() from exc
    return Principal(subject, "demo", PERMISSIONS)


def issue(settings, authorization: str) -> dict:
    if not enabled(settings):
        raise HTTPException(404, "Demo access is unavailable.")
    subject = "demo:" + secrets.token_urlsafe(32)
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":
            raise unauthorized()
        subject = verify(settings, token).subject
    now = int(time.time())
    token = jwt.encode(
        {"sub": subject, "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + LIFETIME},
        signing_key(settings),
        algorithm="HS256",
    )
    return {"access_token": token, "expires_at": now + LIFETIME}
