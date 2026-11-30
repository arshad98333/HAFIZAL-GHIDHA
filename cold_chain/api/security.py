"""API credentials, capability gates, and bounded HTTP requests."""

from __future__ import annotations

import asyncio
import secrets
import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.responses import JSONResponse


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    access_token: SecretStr | None = Field(None, alias="API_ACCESS_TOKEN")
    admin_token: SecretStr | None = Field(None, alias="API_ADMIN_TOKEN")
    cors_origins: list[str] = Field(default_factory=list, alias="API_CORS_ORIGINS")
    enable_pipeline: bool = Field(False, alias="ENABLE_PIPELINE_API")
    environment: str = Field("production", alias="ENVIRONMENT")
    max_body_bytes: int = Field(262_144, ge=1024, le=1_048_576, alias="API_MAX_BODY_BYTES")
    requests_per_minute: int = Field(30, ge=1, le=1000, alias="API_PAID_REQUESTS_PER_MINUTE")

    @model_validator(mode="after")
    def distinct_roles(self):
        if self.access_token and self.admin_token and self.access_token == self.admin_token:
            raise ValueError("Access and operator credentials must be different")
        return self

    @field_validator("access_token", "admin_token")
    @classmethod
    def strong_token(cls, token: SecretStr | None) -> SecretStr | None:
        if token is not None and len(token.get_secret_value()) < 32:
            raise ValueError("API tokens must contain at least 32 characters")
        return token

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, origins: list[str]) -> list[str]:
        from urllib.parse import urlsplit

        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username
            ):
                raise ValueError("CORS entries must be explicit HTTP(S) origins")
        return origins


def _authorize(request: Request, *, admin: bool) -> None:
    settings: ApiSettings = request.app.state.api_settings
    operator = settings.admin_token.get_secret_value() if settings.admin_token else None
    reader = settings.access_token.get_secret_value() if settings.access_token else None
    if not operator and (admin or not reader):
        raise HTTPException(503, "This feature is not configured.")
    scheme, _, supplied = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not supplied:
        raise HTTPException(401, "Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    if operator and secrets.compare_digest(supplied.encode(), operator.encode()):
        return
    if reader and secrets.compare_digest(supplied.encode(), reader.encode()):
        if admin:
            raise HTTPException(403, "Operator access required.")
        return
    raise HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": "Bearer"})


async def require_access(request: Request) -> None:
    _authorize(request, admin=False)
    recent = request.app.state.paid_requests
    now = time.monotonic()
    while recent and recent[0] <= now - 60:
        recent.popleft()
    if len(recent) >= request.app.state.api_settings.requests_per_minute:
        raise HTTPException(429, "Request budget exhausted. Try again later.", headers={"Retry-After": "60"})
    recent.append(now)


def require_admin(request: Request) -> None:
    _authorize(request, admin=True)


def require_pipeline(request: Request, _: Annotated[None, Depends(require_admin)]) -> None:
    settings: ApiSettings = request.app.state.api_settings
    if not settings.enable_pipeline or settings.environment not in {"development", "test"}:
        raise HTTPException(503, "HTTP pipeline execution is disabled. Use the batch CLI.")


class RequestBoundaryMiddleware:
    def __init__(self, app, *, max_body_bytes: int):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secured_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"cache-control", b"no-store"),
                    ]
                )
                if scope.get("scheme") == "https":
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        chunks = []
        size = 0
        deadline = time.monotonic() + 10
        while True:
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                message = await asyncio.wait_for(receive(), timeout=remaining)
            except TimeoutError:
                return await JSONResponse({"detail": "Request body timed out."}, status_code=408)(
                    scope, receive, secured_send
                )
            if message["type"] == "http.disconnect":
                return
            body = message.get("body", b"")
            size += len(body)
            if size > self.max_body_bytes:
                return await JSONResponse({"detail": "Request body too large."}, status_code=413)(
                    scope, receive, secured_send
                )
            chunks.append(body)
            if not message.get("more_body", False):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        await self.app(scope, replay, secured_send)
