import base64
import json
import os
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, make_url, text

from backend.api.app import create_app
from backend.core.config import AppEnv, Settings, SignupMode
from backend.infrastructure.persistence.models import Base
from backend.modules.ai import Capabilities, ChatMessage, ProviderError, TextDelta, Usage
from backend.modules.safety import REPLY_CHECK_PROMPT, SCREENING_PROMPT
from backend.services import Services, create_services

REPOSITORY_ROOT = Path(__file__).parents[1]
PASSWORD = "correct horse battery"  # noqa: S105
TEST_KEY = base64.b64encode(b"k" * 32).decode()


os.environ.setdefault("DATA_ENCRYPTION_KEY", TEST_KEY)


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI")
        pytest.skip("TEST_DATABASE_URL is not set")
    # These tests drop every table, so never let them near a real database.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("The TEST_DATABASE_URL database name must end with '_test'")
    return url


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(
        _env_file=None,
        app_env=AppEnv.TEST,
        database_url=SecretStr(database_url),
        data_encryption_key=SecretStr(TEST_KEY),
        signup_mode=SignupMode.OPEN,
        telegram_bot_token=SecretStr("test-token"),
        telegram_bot_username="test_bot",
    )


@pytest.fixture(scope="session")
def alembic_config(database_url: str) -> Iterator[Config]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("APP_ENV", "test")
        patch.setenv("DATABASE_URL", database_url)
        patch.setenv("DATA_ENCRYPTION_KEY", TEST_KEY)
        yield Config(REPOSITORY_ROOT / "alembic.ini")


@pytest.fixture(scope="session")
def _schema(database_url: str, alembic_config: Config) -> Iterator[Engine]:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = create_engine(database_url.replace("postgresql://", "postgresql+psycopg://"))
    yield engine
    engine.dispose()


@pytest.fixture
def database(_schema: Engine) -> Engine:
    """The current schema without any rows, seen by its owner (no row-level security)."""
    tables = ", ".join(Base.metadata.tables)
    with _schema.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables}"))
    return _schema


@dataclass
class FakeProvider:
    """A language model stand-in that records exactly what it was sent."""

    capabilities: Capabilities = field(
        default_factory=lambda: Capabilities("fake", "fake", is_language_model=True)
    )
    reply: str = "a thoughtful reply"
    failures: int = 0
    fail_midway: bool = False
    usage: Usage | None = None
    # Answers to the safety checks, which are recorded apart from the replies.
    screening: str = "OK"
    check: str = "SAFE"
    checks_fail: bool = False
    checks: list[list[ChatMessage]] = field(default_factory=list)
    calls: list[list[ChatMessage]] = field(default_factory=list)

    async def stream(
        self, messages: Sequence[ChatMessage], max_output_tokens: int, temperature: float
    ) -> AsyncIterator[TextDelta | Usage]:
        if messages[0].content in (SCREENING_PROMPT, REPLY_CHECK_PROMPT):
            self.checks.append(list(messages))
            if self.checks_fail:
                raise ProviderError("down")
            is_screening = messages[0].content == SCREENING_PROMPT
            yield TextDelta(self.screening if is_screening else self.check)
            return
        self.calls.append(list(messages))
        if self.failures:
            self.failures -= 1
            raise ProviderError("down")
        middle = len(self.reply) // 2
        yield TextDelta(self.reply[:middle])
        if self.fail_midway:
            raise ProviderError("cut off")
        yield TextDelta(self.reply[middle:])
        if self.usage:
            yield self.usage

    @property
    def system_prompt(self) -> str:
        return self.calls[-1][0].content


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


@dataclass
class User:
    """A signed-in browser."""

    http: TestClient
    username: str
    recovery_code: str

    def call(self, method: str, path: str, status: int = 200, body: object = None) -> Any:
        response = self.http.request(method, f"/api{path}", json=body)
        assert response.status_code == status, response.text
        return response.json() if response.content else None

    def start_conversation(self, **body: object) -> str:
        return str(self.call("POST", "/conversations", 201, body)["id"])

    def say(self, conversation_id: str, content: str) -> list[tuple[str, dict[str, Any]]]:
        return self.stream(f"/conversations/{conversation_id}/messages", {"content": content})

    def stream(self, path: str, body: object = None) -> list[tuple[str, dict[str, Any]]]:
        response = self.http.post(f"/api{path}", json=body)
        assert response.status_code == 200, response.text
        events = []
        for block in response.text.strip().split("\n\n"):
            name, data = block.split("\n")
            events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
        return events


type Browser = Callable[[], TestClient]
type SignUp = Callable[[str], User]


@pytest.fixture
def services(settings: Settings, provider: FakeProvider, database: Engine) -> Services:
    return create_services(settings, provider)


@pytest.fixture
def new_browser(settings: Settings, services: Services) -> Iterator[Browser]:
    app = create_app(settings, services)
    with ExitStack() as stack:
        # One entered client keeps a single event loop; the others share it.
        main = stack.enter_context(TestClient(app))

        def open_browser() -> TestClient:
            client = TestClient(app, headers={"X-Wanger-Client": "test"})
            client.portal = main.portal
            return client

        yield open_browser


@pytest.fixture
def sign_up(new_browser: Browser) -> SignUp:
    def create(username: str) -> User:
        http = new_browser()
        body = {"username": username, "password": PASSWORD, "is_adult": True}
        response = http.post("/api/auth/sign-up", json=body)
        assert response.status_code == 201, response.text
        return User(http, username, response.json()["recovery_code"])

    return create


@pytest.fixture
def alice(sign_up: SignUp) -> User:
    return sign_up("alice")


@pytest.fixture
def now() -> datetime:
    return datetime.now(UTC)
