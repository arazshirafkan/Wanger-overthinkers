from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import Engine, select

from backend.core.config import Settings, SignupMode
from backend.infrastructure.persistence.models import Base, DeletionTombstone
from tests.conftest import PASSWORD, Browser, SignUp, User


def sign_in(browser: Any, password: str = PASSWORD, **extra: object) -> int:
    body = {"username": "alice", "password": password, **extra}
    return int(browser.post("/api/auth/sign-in", json=body).status_code)


def test_sign_up_sign_in_and_sign_out(alice: User, new_browser: Browser) -> None:
    assert alice.call("GET", "/account")["username"] == "alice"

    other = new_browser()
    assert sign_in(other, "wrong password") == 401
    assert sign_in(other) == 204
    assert other.get("/api/account").status_code == 200

    other.post("/api/auth/sign-out")
    assert other.get("/api/account").status_code == 401
    assert alice.http.get("/api/account").status_code == 200

    assert sign_in(other) == 204
    alice.call("POST", "/auth/sign-out-everywhere", 204)
    assert other.get("/api/account").status_code == 401


def test_the_session_cookie_is_not_readable_by_scripts(alice: User, new_browser: Browser) -> None:
    response = new_browser().post(
        "/api/auth/sign-in", json={"username": "alice", "password": PASSWORD}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie


@pytest.mark.parametrize(
    "change",
    [{"is_adult": False}, {"password": "short"}, {"username": "a b"}, {"username": "x@y.com"}],
)
def test_sign_up_rejects(new_browser: Browser, change: dict[str, object]) -> None:
    body = {"username": "bob", "password": PASSWORD, "is_adult": True} | change
    assert new_browser().post("/api/auth/sign-up", json=body).status_code == 422


def test_usernames_are_unique_regardless_of_case(alice: User, new_browser: Browser) -> None:
    body = {"username": "ALICE", "password": PASSWORD, "is_adult": True}
    assert new_browser().post("/api/auth/sign-up", json=body).status_code == 409


def test_recovery_replaces_password_code_and_sessions(alice: User, new_browser: Browser) -> None:
    browser = new_browser()
    body = {
        "username": "alice",
        "recovery_code": alice.recovery_code,
        "new_password": "a brand new password",
    }
    assert browser.post("/api/auth/recover", json=body).status_code == 200
    assert alice.http.get("/api/account").status_code == 401
    assert sign_in(browser) == 401
    assert sign_in(browser, "a brand new password") == 204
    assert browser.post("/api/auth/recover", json=body).status_code == 401  # single use


def test_password_guessing_is_limited(alice: User, new_browser: Browser) -> None:
    browser = new_browser()
    results = [sign_in(browser, f"wrong password {i}") for i in range(11)]
    assert results == [401] * 10 + [429]


def test_deactivation_blocks_until_the_owner_returns(alice: User, new_browser: Browser) -> None:
    alice.call("POST", "/account/deactivate", 403, {"password": "wrong password"})
    alice.call("POST", "/account/deactivate", 204, {"password": PASSWORD})
    browser = new_browser()
    assert sign_in(browser) == 409
    assert sign_in(browser, reactivate=True) == 204
    assert browser.get("/api/account").status_code == 200


def test_deleting_an_account_leaves_no_rows_behind(
    sign_up: SignUp, alice: User, database: Engine
) -> None:
    for user in (alice, sign_up("bob")):
        conversation = user.start_conversation()
        user.say(conversation, "hello")
        user.call("PUT", "/consents/health", 204, {"granted": True})
        memory = {
            "content": "note",
            "sensitivity": "sensitive",
            "sensitive_category": "health",
            "source_conversation_id": conversation,
        }
        user.call("POST", "/memories", 201, memory)
        user.call("POST", "/account/telegram")
        user.call("POST", "/goals", 201, {"title": "x"})
        exercise = {"kind": "sort_the_worry", "answers": {"worry": "x"}}
        user.call("POST", "/exercises", 201, exercise)
        companion = user.call("GET", "/companion")
        user.call("PUT", "/companion", 204, companion | {"enabled": True})

    alice.call("POST", "/account/delete", 204, {"password": PASSWORD})

    with database.connect() as connection:
        for table in Base.metadata.sorted_tables:
            if "account_id" in table.columns:
                owners = set(connection.scalars(select(table.c.account_id)))
                # Bob's rows prove that the table was filled. Costs stay, without the person.
                expected = 2 if table.name == "ai_usage" else 1
                assert len(owners) == expected, table.name
                assert (None in owners) == (table.name == "ai_usage")
        deleted = set(connection.scalars(select(DeletionTombstone.table_name)))
    assert deleted == {"accounts", "conversations", "messages", "goals", "exercises", "memories"}


def test_export_contains_the_data_but_no_secrets(alice: User) -> None:
    conversation = alice.start_conversation()
    alice.say(conversation, "سلام دنیا")
    alice.call("POST", "/memories", 201, {"content": "likes tea", "sensitivity": "normal"})

    data = alice.call("GET", "/account/export")
    assert [m["content"] for m in data["conversations"][0]["messages"]] == [
        "سلام دنیا",
        "a thoughtful reply",
    ]
    assert data["memories"][0]["content"] == "likes tea"
    assert "hash" not in str(data)

    readable = alice.http.get("/api/account/export?format=markdown").text
    assert "سلام دنیا" in readable
    assert "likes tea" in readable


@pytest.mark.parametrize(
    ("mode", "code", "status"), [("closed", None, 403), ("invite", "no", 403), ("invite", "x", 201)]
)
def test_sign_up_modes(
    settings: Settings, new_browser: Browser, mode: str, code: str | None, status: int
) -> None:

    settings.signup_mode = SignupMode(mode)
    settings.signup_invite_code = SecretStr("x")
    body = {"username": "bob", "password": PASSWORD, "is_adult": True, "invite_code": code}
    assert new_browser().post("/api/auth/sign-up", json=body).status_code == status
