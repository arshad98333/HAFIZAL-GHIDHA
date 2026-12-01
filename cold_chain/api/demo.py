"""Short-lived visitor credentials, separate from the server's shared access token."""

import hashlib
import hmac
import ipaddress
import re
import secrets
import time

import jwt
from fastapi import HTTPException, Request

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
            options={"require": ["sub", "iss", "aud", "iat", "exp", "network"]},
        )
        subject = claims["sub"]
        if not isinstance(subject, str) or not subject.startswith("demo:") or len(subject) != 48:
            raise ValueError("Invalid visitor identity")
        if claims["exp"] - claims["iat"] != LIFETIME:
            raise ValueError("Invalid lifetime")
        if not isinstance(claims["network"], str) or not re.fullmatch(r"[0-9a-f]{64}", claims["network"]):
            raise ValueError("Invalid network quota")
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        raise unauthorized() from exc
    return Principal(subject, "demo", PERMISSIONS, demo_network=claims["network"])


def network_key(request: Request) -> str:
    settings = request.app.state.api_settings
    if settings.demo_trust_azure_ingress:
        # ACA appends the trusted address on the right. Earlier entries are client-controlled.
        address = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    else:
        address = request.client.host if request.client else ""
    try:
        ip = ipaddress.ip_address(address)
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        network = str(ipaddress.ip_network(f"{ip}/{64 if ip.version == 6 else 32}", strict=False))
    except ValueError as exc:
        raise HTTPException(503, "Demo access cannot identify the requesting network.") from exc
    return hmac.digest(signing_key(settings), ("network:" + network).encode(), hashlib.sha256).hex()


async def issue(request: Request, book) -> dict:
    settings = request.app.state.api_settings
    if not enabled(settings):
        raise HTTPException(404, "Demo access is unavailable.")
    network = network_key(request)
    await book.reserve_demo_quota("issue-minute", network, 1, 10, 60)
    await book.reserve_demo_quota("issue-day", network, 1, 60, 86400)
    subject = "demo:" + secrets.token_urlsafe(32)
    authorization = request.headers.get("Authorization", "")
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":
            raise unauthorized()
        subject = verify(settings, token).subject
    now = int(time.time())
    token = jwt.encode(
        {"sub": subject, "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + LIFETIME, "network": network},
        signing_key(settings),
        algorithm="HS256",
    )
    return {"access_token": token, "expires_at": now + LIFETIME}


async def admit(request: Request, book, *, reservation: int = 0) -> None:
    principal = request.state.principal
    if principal.actor_type != "demo":
        return
    # Bind use as well as issuance: copied tokens cannot pool allowances from other networks.
    network = network_key(request)
    if network != principal.demo_network:
        raise HTTPException(401, "Your network changed. Refresh to start a new demo visit.")
    await book.reserve_demo_quota("request-minute", network, 1, 5, 60)
    if reservation:
        settings = request.app.state.api_settings
        await book.reserve_demo_quota("visitor-day", principal.subject, reservation, 100_000, 86400)
        await book.reserve_demo_quota(
            "network-day", network, reservation, min(200_000, settings.daily_token_budget // 5), 86400
        )
