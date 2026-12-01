"""Public probes share the API connection pool and never disclose configuration."""

import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from cold_chain.api.deps import logbook_dep
from cold_chain.config import get_runtime_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    try:
        get_runtime_settings()
        return {"status": "ok", "checks": ["config"]}
    except Exception:
        return JSONResponse({"status": "error", "error": "Service configuration is unavailable."}, 503)


@router.get("/ready")
async def ready(request: Request):
    async with request.app.state.readiness_lock:
        checked_at, available = request.app.state.readiness
        if time.monotonic() - checked_at >= 10:
            try:
                async for book in logbook_dep(request, get_runtime_settings()):
                    await book.db.command("ping")
                available = True
            except Exception:
                available = False
            request.app.state.readiness = (time.monotonic(), available)
    return JSONResponse({"status": "ready" if available else "not_ready"}, 200 if available else 503)
