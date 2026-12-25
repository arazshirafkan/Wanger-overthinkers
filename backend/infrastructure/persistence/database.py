import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

logger = logging.getLogger(__name__)


class Database:
    """Every transaction runs as `wanger_app`, which row-level security applies to.

    That role does not own the tables, so forgetting an account filter returns no rows
    instead of somebody else's.
    """

    def __init__(self, url: str) -> None:
        # hide_parameters: bound values may be private and must not reach errors or logs.
        self.engine = create_async_engine(url, hide_parameters=True, pool_pre_ping=True)

    @asynccontextmanager
    async def system(self) -> AsyncIterator[AsyncSession]:
        """A transaction without an account: sign-in, usage limits. Sees no private rows."""
        async with AsyncSession(self.engine, expire_on_commit=False) as session, session.begin():
            await session.execute(text("SET LOCAL ROLE wanger_app"))
            yield session

    @asynccontextmanager
    async def account(self, account_id: UUID) -> AsyncIterator[AsyncSession]:
        """A transaction that sees only this account's private rows."""
        async with self.system() as session:
            await session.execute(
                text("SELECT set_config('app.account_id', :id, true)"), {"id": str(account_id)}
            )
            yield session

    async def is_reachable(self, timeout_seconds: float = 2.0) -> bool:
        try:
            async with asyncio.timeout(timeout_seconds), self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except (SQLAlchemyError, OSError, TimeoutError):
            logger.warning("Database is not reachable", exc_info=True)
            return False
        return True

    async def close(self) -> None:
        await self.engine.dispose()
