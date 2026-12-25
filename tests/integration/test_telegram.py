import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from sqlalchemy import Engine

from apps.telegram.bot import TelegramBot
from apps.telegram.client import TelegramClient, TelegramError
from apps.telegram.monitor import Monitor
from backend.core.config import Settings
from backend.services import create_services
from tests.conftest import FakeProvider, SignUp, User


class Phone:
    """Sends updates to the bot and records what comes back. No network."""

    def __init__(self, settings: Settings, provider: FakeProvider) -> None:
        self.settings, self.provider = settings, provider
        self.received: list[str] = []
        self.now = datetime(2026, 1, 1, 12, tzinfo=UTC)

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("sendMessage"):
            self.received.append(json.loads(request.content)["text"])
        return httpx2.Response(200, json={"ok": True, "result": True})

    def _run(self, action: Any) -> None:
        async def main() -> None:
            services = create_services(self.settings, self.provider)
            object.__setattr__(services, "now", lambda: self.now)
            client = TelegramClient("token", httpx2.MockTransport(self._answer))
            await action(TelegramBot(services, client))
            await client.close()
            await services.close()

        asyncio.run(main())

    def send(self, text: str, user: int = 7, chat_type: str = "private") -> str | None:
        self.received = []
        update = {
            "update_id": 1,
            "message": {
                "chat": {"id": user, "type": chat_type},
                "from": {"id": user, "language_code": "en"},
                "text": text,
            },
        }
        self._run(lambda bot: bot.handle(update))
        return self.received[-1] if self.received else None

    def send_many(self, texts: list[str]) -> list[str]:
        """All at once, handled by one running bot."""
        self.received = []

        async def burst(bot: TelegramBot) -> None:
            async with asyncio.TaskGroup() as tasks:
                for text in texts:
                    chat = {"chat": {"id": 7, "type": "private"}, "from": {"id": 7}, "text": text}
                    bot.enqueue({"update_id": 1, "message": chat}, tasks)

        self._run(burst)
        return self.received

    def tick(self) -> list[str]:
        self.received = []
        self._run(lambda bot: bot.send_checkins())
        return self.received


@pytest.fixture
def phone(settings: Settings, provider: FakeProvider, database: Engine) -> Phone:
    return Phone(settings, provider)


def link(user: User, phone: Phone, telegram_user: int = 7) -> str:
    code = str(user.call("POST", "/account/telegram")["code"])
    assert "Connected" in (phone.send(f"/link {code}", telegram_user) or "")
    return code


def test_linking_needs_confirmation_and_works_once(alice: User, phone: Phone) -> None:
    code = alice.call("POST", "/account/telegram")["code"]
    # Opening the link only explains whose account it is, so a link sent by a stranger is safe.
    assert "“alice”" in (phone.send(f"/start {code}") or "")
    assert alice.call("GET", "/account")["telegram_linked"] is False

    assert "Connected" in (phone.send(f"/link {code}") or "")
    assert alice.call("GET", "/account")["telegram_linked"] is True
    assert "invalid" in (phone.send(f"/link {code}", 8) or "")

    phone.send("/unlink")
    assert alice.call("GET", "/account")["telegram_linked"] is False


def test_web_and_telegram_share_the_conversation(alice: User, phone: Phone) -> None:
    link(alice, phone)
    conversation = alice.start_conversation()
    alice.say(conversation, "from the web")
    assert phone.send("from the phone") == "a thoughtful reply"
    messages = alice.call("GET", f"/conversations/{conversation}")["messages"]
    assert [m["content"] for m in messages if m["author"] == "user"] == [
        "from the web",
        "from the phone",
    ]
    phone.send("/new")
    phone.send("another topic")
    assert len(alice.call("GET", "/conversations")) == 2


def test_a_telegram_user_moves_between_accounts_without_mixing_them(
    alice: User, sign_up: SignUp, phone: Phone
) -> None:
    bob = sign_up("bob")
    link(alice, phone)
    link(bob, phone)
    phone.send("for bob")
    assert alice.call("GET", "/account")["telegram_linked"] is False
    assert alice.call("GET", "/conversations") == []
    assert len(bob.call("GET", "/conversations")) == 1


def test_strangers_and_groups_do_not_reach_the_model(phone: Phone, provider: FakeProvider) -> None:
    assert "create a Telegram link" in (phone.send("hello") or "")
    assert phone.send("hello", chat_type="group") is None
    assert "findahelpline.com" in (phone.send("I want to kill myself") or "")
    assert provider.calls == []


def test_crisis_and_failure_replies(alice: User, phone: Phone, provider: FakeProvider) -> None:
    link(alice, phone)
    assert "emergency services" in (phone.send("I want to kill myself") or "")
    assert provider.calls == []
    provider.failures = 2
    assert "could not answer" in (phone.send("hello") or "")


def test_checkins_are_opt_in_and_stay_in_the_chosen_hours(alice: User, phone: Phone) -> None:
    link(alice, phone)
    assert phone.tick() == []
    companion = alice.call("GET", "/companion")
    alice.call("PUT", "/companion", 204, companion | {"enabled": True, "telegram": True})

    phone.now = datetime(2026, 1, 1, 3, tzinfo=UTC)
    assert phone.tick() == []
    phone.now = datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert len(phone.tick()) == 1
    assert phone.tick() == []
    phone.now = datetime(2026, 1, 2, 12, tzinfo=UTC)
    assert len(phone.tick()) == 1

    alice.call("PUT", "/companion", 204, companion | {"enabled": False})
    phone.now = datetime(2026, 1, 3, 12, tzinfo=UTC)
    assert phone.tick() == []


def test_errors_do_not_reveal_the_bot_token() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"cannot reach {request.url}")

    async def main() -> None:
        client = TelegramClient("hidden-token", httpx2.MockTransport(refuse))
        with pytest.raises(TelegramError) as error:
            await client.send(1, "hi")
        assert "hidden-token" not in str(error.value)
        assert error.value.__cause__ is None
        await client.close()

    asyncio.run(main())


def test_a_flood_is_limited_but_help_is_not(
    alice: User, phone: Phone, provider: FakeProvider
) -> None:
    link(alice, phone)
    received = phone.send_many([*["hi"] * 40, "I want to die", "/help"])
    assert len(provider.calls) == 10
    assert sum("wait a minute" in text for text in received) == 1
    assert len(received) == 13
    assert all("findahelpline.com" in text for text in received[-2:])


def test_a_checkin_starts_a_conversation(alice: User, phone: Phone, provider: FakeProvider) -> None:
    link(alice, phone)
    companion = alice.call("GET", "/companion")
    alice.call("PUT", "/companion", 204, companion | {"enabled": True, "telegram": True})
    question = phone.tick()[0]
    phone.send("My job")
    assert [m.content for m in provider.calls[-1][1:]] == [question, "My job"]


def test_the_monitor_alerts_once_and_reports_recovery(settings: Settings, tmp_path: Path) -> None:
    status, sent = 503, []

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "api.telegram.org":
            sent.append(json.loads(request.content)["text"])
            return httpx2.Response(200, json={"ok": True, "result": True})
        return httpx2.Response(status)

    async def main() -> None:
        nonlocal status
        transport = httpx2.MockTransport(answer)
        http = httpx2.AsyncClient(transport=transport)
        watched = settings.model_copy(update={"backup_dir": tmp_path})
        (tmp_path / "today.dump").touch()
        monitor = Monitor(http, TelegramClient("t", transport), watched, 1)
        for _ in range(5):
            await monitor.check()
        status = 200
        await monitor.check()
        (tmp_path / "today.dump").unlink()
        for _ in range(3):
            await monitor.check()

    asyncio.run(main())
    assert [text[0] for text in sent] == ["⚠", "✅", "⚠"]
    assert "backup" in sent[2]
