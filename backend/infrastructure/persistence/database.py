import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

logger = logging.getLogger(__name__)


def create_engine(database_url: str) -> AsyncEngine:
    # hide_parameters: bound values may be private content and must not reach errors or logs.
    return create_async_engine(database_url, hide_parameters=True, pool_pre_ping=True)


async def is_reachable(engine: AsyncEngine, timeout_seconds: float = 2.0) -> bool:
    try:
        async with asyncio.timeout(timeout_seconds), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError, TimeoutError):
        logger.warning("Database is not reachable", exc_info=True)
        return False
    return True
