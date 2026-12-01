"""Public login configuration and the caller's verified capabilities."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from cold_chain.api import demo
from cold_chain.api.auth0 import Principal
from cold_chain.api.deps import logbook_dep
from cold_chain.api.security import authenticate

router = APIRouter(prefix="/auth", tags=["identity"])


@router.get("/config")
def configuration(request: Request):
    settings = request.app.state.api_settings
    return {
        "mode": settings.auth_mode,
        "domain": settings.auth0_domain,
        "audience": settings.auth0_audience,
        "client_id": settings.auth0_spa_client_id,
        "public_demo": demo.enabled(settings),
    }


@router.post("/demo-session")
async def demo_session(request: Request, book=Depends(logbook_dep)):
    return await demo.issue(request, book)


@router.get("/me")
async def identity(principal: Annotated[Principal, Depends(authenticate)]):
    return {
        "actor_type": principal.actor_type,
        "permissions": sorted(principal.permissions),
        "workspaces": principal.workspaces,
    }
