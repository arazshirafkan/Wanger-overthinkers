from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, HTTPException, Request

from backend.api.rate_limit import RateLimiter
from backend.core.config import AppEnv, Settings
from backend.services import Services


def get_services(request: Request) -> Services:
    return cast(Services, request.app.state.services)


def get_limiter(request: Request) -> RateLimiter:
    return cast(RateLimiter, request.app.state.limiter)


ServicesDep = Annotated[Services, Depends(get_services)]
LimiterDep = Annotated[RateLimiter, Depends(get_limiter)]


def session_cookie(settings: Settings) -> str:
    # The __Host- prefix makes browsers insist on Secure and forbids subdomains setting it.
    return "__Host-session" if settings.app_env is AppEnv.PRODUCTION else "session"


async def current_account(request: Request, services: ServicesDep) -> UUID:
    token = request.cookies.get(session_cookie(services.settings))
    account_id = await services.accounts.account_for_session(token) if token else None
    if account_id is None:
        raise HTTPException(401, "Sign in required")
    return account_id


AccountDep = Annotated[UUID, Depends(current_account)]


def reject_cross_site_requests(request: Request) -> None:
    """Other sites cannot send a custom header without CORS permission, which we never give."""
    if request.method not in {"GET", "HEAD"} and "x-wanger-client" not in request.headers:
        raise HTTPException(403, "Missing X-Wanger-Client header")
