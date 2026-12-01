"""FastAPI application factory."""

from __future__ import annotations

from collections import deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cold_chain.api.routes import compliance, data, export, health, jobs, liveops, pipeline, simulate, waves
from cold_chain.api.security import (
    ApiSettings,
    RequestBoundaryMiddleware,
    require_access,
    require_admin,
    require_pipeline,
)


def create_app() -> FastAPI:
    settings = ApiSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        client = getattr(app.state, "azure_advisory", None)
        if client:
            await client.aclose()

    app = FastAPI(
        title="GCC Cold-Chain Pipeline API",
        description="HTTP API for wave planning, generation, Gate A/B evaluation, and corpus reads.",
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
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(RequestBoundaryMiddleware, max_body_bytes=settings.max_body_bytes)
    app.state.api_settings = settings
    app.state.paid_requests = deque()

    app.include_router(health.router)
    app.include_router(simulate.router)
    app.include_router(waves.router, dependencies=[Depends(require_admin)])
    app.include_router(data.router, dependencies=[Depends(require_admin)])
    app.include_router(pipeline.router, dependencies=[Depends(require_pipeline)])
    app.include_router(jobs.router, dependencies=[Depends(require_admin)])
    app.include_router(compliance.router, dependencies=[Depends(require_access)])
    app.include_router(liveops.router)
    app.include_router(export.router, dependencies=[Depends(require_access)])

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {
            "service": "gcc-cold-chain-pipeline",
            "docs": "/docs",
            "health": "/health",
            "ready": "/ready",
        }

    return app
