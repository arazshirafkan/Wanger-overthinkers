from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from backend.infrastructure.persistence.database import is_reachable

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "unavailable"]


@router.get("/live")
async def live() -> Health:
    """The process is running. Does not touch dependencies."""
    return Health(status="ok")


@router.get("/ready", responses={503: {"model": Health}})
async def ready(request: Request, response: Response) -> Health:
    """The service can do useful work, i.e. the database answers."""
    if await is_reachable(request.app.state.engine):
        return Health(status="ok")
    response.status_code = 503
    return Health(status="unavailable")
