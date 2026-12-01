"""Validate Auth0 access tokens using tenant-owned signing keys."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic

import httpx
import jwt
from fastapi import HTTPException


@dataclass(frozen=True)
class Principal:
    subject: str
    actor_type: str
    permissions: frozenset[str]
    demo_network: str | None = None

    @property
    def workspaces(self) -> list[str]:
        return sorted(
            role for role in ("qa", "transport", "business", "training") if f"workspace:{role}" in self.permissions
        )

    def audit_identity(self) -> dict[str, str]:
        return {"subject": self.subject, "type": self.actor_type}


def unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid or expired access token.", headers={"WWW-Authenticate": "Bearer"})


class Auth0Verifier:
    def __init__(self, domain: str, audience: str):
        self.issuer = f"https://{domain}/"
        self.audience = audience
        self.http = httpx.AsyncClient(timeout=5, follow_redirects=False)
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at = 0.0
        self._attempted_at = 0.0
        self._lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self.http.aclose()

    async def _key(self, kid: str) -> jwt.PyJWK:
        async with self._lock:
            now = monotonic()
            fresh = self._fetched_at > 0 and now - self._fetched_at < 300
            if fresh and kid in self._keys:
                return self._keys[kid]
            if now - self._attempted_at >= 10:
                self._attempted_at = now
                try:
                    response = await self.http.get(self.issuer + ".well-known/jwks.json")
                    response.raise_for_status()
                    keys = response.json()["keys"]
                    parsed = {
                        item["kid"]: jwt.PyJWK.from_dict(item, algorithm="RS256")
                        for item in keys
                        if item.get("kty") == "RSA"
                        and item.get("use", "sig") == "sig"
                        and item.get("alg", "RS256") == "RS256"
                        and isinstance(item.get("kid"), str)
                    }
                    if not parsed:
                        raise ValueError("No signing keys available")
                    self._keys = parsed
                    self._fetched_at = now
                except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, jwt.PyJWTError) as exc:
                    raise HTTPException(503, "Identity verification is temporarily unavailable.") from exc
            if self._fetched_at == 0 or now - self._fetched_at >= 300:
                raise HTTPException(503, "Identity verification is temporarily unavailable.")
            if kid not in self._keys:
                raise unauthorized()
            return self._keys[kid]

    async def verify(self, token: str) -> Principal:
        if len(token) > 16_384:
            raise unauthorized()
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
                raise unauthorized()
            key = await self._key(header["kid"])
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
                leeway=5,
            )
            if not isinstance(claims["sub"], str) or not claims["sub"]:
                raise unauthorized()
            scope = claims.get("scope", "")
            if not isinstance(scope, str):
                raise unauthorized()
            permissions = set(scope.split())
            if "permissions" in claims:
                granted = claims["permissions"]
                if not isinstance(granted, list) or not all(isinstance(p, str) for p in granted):
                    raise unauthorized()
                permissions.intersection_update(granted)
            actor = (
                "agent" if claims.get("gty") == "client-credentials" or claims["sub"].endswith("@clients") else "user"
            )
            return Principal(claims["sub"], actor, frozenset(permissions))
        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise unauthorized() from exc
