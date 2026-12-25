from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from backend.api import account, auth, conversations, health, memories
from backend.api.dependencies import reject_cross_site_requests
from backend.api.errors import register_error_handlers
from backend.api.middleware import BodyLimitMiddleware, RequestContextMiddleware
from backend.api.rate_limit import RateLimiter
from backend.core.config import AppEnv, Settings
from backend.core.logging import configure_logging
from backend.services import Services, create_services


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    services = services or create_services(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await services.close()

    is_production = settings.app_env is AppEnv.PRODUCTION
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.services = services
    app.state.limiter = RateLimiter()
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(RequestContextMiddleware, is_production=is_production)
    register_error_handlers(app)
    app.include_router(health.router)
    api = APIRouter(prefix="/api", dependencies=[Depends(reject_cross_site_requests)])
    for module in (auth, account, conversations, memories):
        api.include_router(module.router)
    app.include_router(api)
    if settings.web_dist:
        app.mount("/", StaticFiles(directory=settings.web_dist, html=True), name="web")
    return app
