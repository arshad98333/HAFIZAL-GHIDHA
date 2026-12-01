"""FastAPI application factory."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cold_chain.api.auth0 import Auth0Verifier
from cold_chain.api.routes import (
    auth,
    cases,
    compliance,
    data,
    export,
    health,
    jobs,
    liveops,
    pipeline,
    simulate,
    waves,
)
from cold_chain.api.security import (
    ApiSettings,
    RequestBoundaryMiddleware,
    require_access,
    require_admin,
    require_export,
    require_pipeline,
)
from cold_chain.observability.api import RequestTelemetryMiddleware, configure_api_logging


def create_app() -> FastAPI:
    settings = ApiSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_api_logging()
        yield
        book = getattr(app.state, "logbook", None)
        if book:
            await book.__aexit__(None, None, None)
        client = getattr(app.state, "azure_advisory", None)
        if client:
            await client.aclose()
        verifier = getattr(app.state, "auth0_verifier", None)
        if verifier:
            await verifier.aclose()

    app = FastAPI(
        title="GCC Cold-Chain Advisory API",
        description="Shipment simulation, advisory questions and reports, with protected batch operations.",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "Last-Event-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestBoundaryMiddleware, max_body_bytes=settings.max_body_bytes)
    app.add_middleware(RequestTelemetryMiddleware)
    app.state.api_settings = settings
    app.state.paid_requests = defaultdict(deque)
    app.state.storage_lock = asyncio.Lock()
    app.state.readiness_lock = asyncio.Lock()
    app.state.readiness = (0.0, False)
    if settings.auth_mode == "auth0":
        app.state.auth0_verifier = Auth0Verifier(settings.auth0_domain, settings.auth0_audience)

    app.include_router(cases.router)
    app.include_router(auth.router)
    app.include_router(health.router)
    app.include_router(simulate.router)
    app.include_router(waves.router, dependencies=[Depends(require_admin)])
    app.include_router(data.router, dependencies=[Depends(require_admin)])
    app.include_router(pipeline.router, dependencies=[Depends(require_pipeline)])
    app.include_router(jobs.router, dependencies=[Depends(require_admin)])
    app.include_router(compliance.router, dependencies=[Depends(require_access)])
    app.include_router(liveops.router)
    app.include_router(export.router, dependencies=[Depends(require_export)])

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {
            "service": "gcc-cold-chain-pipeline",
            "docs": "/docs",
            "health": "/health",
            "ready": "/ready",
        }

    return app
