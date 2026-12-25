from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api import health
from backend.api.errors import register_error_handlers
from backend.api.middleware import RequestContextMiddleware
from backend.core.config import AppEnv, Settings
from backend.core.logging import configure_logging
from backend.infrastructure.persistence.database import create_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings.database_url.get_secret_value())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    is_production = settings.app_env is AppEnv.PRODUCTION
    app = FastAPI(
        title=settings.app_name,
        lifespan=lifespan,
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.engine = engine
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(health.router)
    return app
