import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, make_url

from backend.core.config import AppEnv, Settings

REPOSITORY_ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def settings() -> Settings:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI")
        pytest.skip("TEST_DATABASE_URL is not set")
    # These tests drop every table, so never let them near a real database.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("The TEST_DATABASE_URL database name must end with '_test'")
    return Settings(app_env=AppEnv.TEST, database_url=SecretStr(url))


@pytest.fixture
def alembic_config(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", settings.database_url.get_secret_value())
    return Config(REPOSITORY_ROOT / "alembic.ini")


@pytest.fixture
def database(settings: Settings, alembic_config: Config) -> Iterator[Engine]:
    """An empty database at the latest schema version."""
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(settings.database_url.get_secret_value())
    yield engine
    engine.dispose()
