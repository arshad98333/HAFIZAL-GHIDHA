"""API credentials, capability gates, and bounded HTTP requests."""

from __future__ import annotations

import asyncio
import re
import secrets
import time
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.responses import JSONResponse

from cold_chain.api import demo
from cold_chain.api.auth0 import Principal

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="AccessToken",
    description="API access token from Auth0 or /auth/demo-session; the server enforces endpoint permissions.",
)


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    auth_mode: Literal["legacy", "auth0"] = Field("legacy", alias="AUTH_MODE")
    public_demo_enabled: bool = Field(False, alias="PUBLIC_DEMO_ENABLED")
    demo_trust_azure_ingress: bool = Field(False, alias="DEMO_TRUST_AZURE_INGRESS")
    auth0_domain: str = Field("", alias="AUTH0_DOMAIN")
    auth0_audience: str = Field("", alias="AUTH0_AUDIENCE")
    auth0_spa_client_id: str = Field("", alias="AUTH0_SPA_CLIENT_ID")

    access_token: SecretStr | None = Field(None, alias="API_ACCESS_TOKEN")
    admin_token: SecretStr | None = Field(None, alias="API_ADMIN_TOKEN")
    cors_origins: list[str] = Field(default_factory=list, alias="API_CORS_ORIGINS")
    enable_pipeline: bool = Field(False, alias="ENABLE_PIPELINE_API")
    environment: str = Field("production", alias="ENVIRONMENT")
    max_body_bytes: int = Field(262_144, ge=1024, le=1_048_576, alias="API_MAX_BODY_BYTES")
    daily_token_budget: int = Field(1_000_000, ge=25000, alias="API_DAILY_TOKEN_BUDGET")
    requests_per_minute: int = Field(30, ge=1, le=1000, alias="API_PAID_REQUESTS_PER_MINUTE")

    @model_validator(mode="after")
    def validate_identity_configuration(self):
        if self.auth_mode == "auth0":
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", self.auth0_domain):
                raise ValueError("AUTH0_DOMAIN must be a tenant hostname without a scheme or path")
            if not self.auth0_audience or not self.auth0_spa_client_id:
                raise ValueError("Auth0 requires an API audience and a separate SPA client ID")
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


async def authenticate(
    request: Request, _: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None
) -> Principal:
    if getattr(request.state, "principal", None):
        return request.state.principal
    settings: ApiSettings = request.app.state.api_settings
    if settings.auth_mode == "legacy" and not settings.admin_token and not settings.access_token:
        raise HTTPException(503, "This feature is not configured.")
    scheme, _, supplied = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not supplied:
        raise HTTPException(401, "Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    if settings.auth_mode == "auth0":
        principal = await request.app.state.auth0_verifier.verify(supplied)
    else:
        operator = settings.admin_token.get_secret_value() if settings.admin_token else None
        reader = settings.access_token.get_secret_value() if settings.access_token else None
        if operator and secrets.compare_digest(supplied.encode(), operator.encode()):
            principal = Principal("legacy-operator", "legacy", frozenset({"*"}))
        elif reader and secrets.compare_digest(supplied.encode(), reader.encode()):
            principal = Principal(
                "legacy-reader", "legacy", frozenset({"ask:compliance", "explain:scenarios", "export:reports"})
            )
        elif demo.enabled(settings):
            principal = demo.verify(settings, supplied)
        else:
            raise HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": "Bearer"})
    request.state.principal = principal
    return principal


async def _authorize(request: Request, *, permission: str) -> None:
    settings: ApiSettings = request.app.state.api_settings
    if (
        settings.auth_mode == "legacy"
        and not settings.admin_token
        and (permission in {"read:operations", "run:pipeline"} or not settings.access_token)
    ):
        raise HTTPException(503, "This feature is not configured.")
    principal = await authenticate(request)
    legacy_operator = principal.actor_type == "legacy" and "*" in principal.permissions
    if permission not in principal.permissions and not legacy_operator:
        raise HTTPException(403, "Your account does not have permission for this action.")


def budget_subject(request: Request) -> str:
    principal = request.state.principal
    return "demo-network:" + principal.demo_network if principal.actor_type == "demo" else principal.subject


def _check_paid_request(request: Request) -> float:
    recent = request.app.state.paid_requests[budget_subject(request)]
    now = time.monotonic()
    while recent and recent[0] <= now - 60:
        recent.popleft()
    if len(recent) >= request.app.state.api_settings.requests_per_minute:
        raise HTTPException(429, "Request budget exhausted. Try again later.", headers={"Retry-After": "60"})
    return now


def _admit_paid_request(request: Request) -> float:
    now = _check_paid_request(request)
    request.app.state.paid_requests[budget_subject(request)].append(now)
    return now


async def admit_ai_request(request: Request, book, reservation: int = 100_000) -> None:
    await demo.admit(request, book, reservation=reservation)
    ticket = _admit_paid_request(request)
    try:
        await book.reserve_api_tokens(
            "public-demo" if request.state.principal.actor_type == "demo" else budget_subject(request),
            reservation,
            request.app.state.api_settings.daily_token_budget,
        )
    except Exception:
        recent = request.app.state.paid_requests[budget_subject(request)]
        if ticket in recent:
            recent.remove(ticket)
        raise


async def require_access(request: Request, _: Annotated[Principal, Depends(authenticate)]) -> None:
    await _authorize(request, permission="ask:compliance")
    _check_paid_request(request)


async def require_export(request: Request, _: Annotated[Principal, Depends(authenticate)]) -> None:
    await _authorize(request, permission="export:reports")
    _check_paid_request(request)


async def require_narration(request: Request, _: Annotated[Principal, Depends(authenticate)]) -> None:
    await _authorize(request, permission="explain:scenarios")
    _check_paid_request(request)


async def require_admin(request: Request, _: Annotated[Principal, Depends(authenticate)]) -> None:
    await _authorize(request, permission="read:operations")


async def require_pipeline(request: Request, _: Annotated[Principal, Depends(authenticate)]) -> None:
    await _authorize(request, permission="run:pipeline")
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
