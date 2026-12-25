"""One user must never reach another user's data, on any endpoint."""

import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from backend.infrastructure.persistence.models import ROW_LEVEL_SECURITY_TABLES, Base
from tests.conftest import Browser, SignUp, User

PUBLIC = {
    "/api/auth/sign-up",
    "/api/auth/sign-in",
    "/api/auth/recover",
    "/api/auth/sign-out",
    "/api/resources",
    "/api/countries",
    "/api/service",
}
EXERCISE = {"kind": "sort_the_worry", "answers": {"worry": "secret"}}
MEMORY = {"content": "secret", "sensitivity": "normal"}
# A valid body per route, so a refusal can only come from the ownership check.
BODIES: dict[tuple[str, str], object] = {
    ("PUT", "/api/conversations/{conversation_id}"): {"role": "analyst"},
    ("POST", "/api/conversations/{conversation_id}/messages"): {"content": "hi"},
    ("PUT", "/api/conversations/{conversation_id}/messages/{message_id}/rating"): {"rating": 1},
    ("PUT", "/api/memories/{memory_id}"): MEMORY,
    ("PUT", "/api/goals/{goal_id}"): {"title": "x"},
}


def operations(client: TestClient) -> list[tuple[str, str]]:
    paths: dict[str, dict[str, Any]] = client.get("/openapi.json").json()["paths"]
    return [(m.upper(), p) for p, methods in paths.items() for m in methods if "/api/" in p]


def test_every_endpoint_requires_sign_in(new_browser: Browser) -> None:
    browser = new_browser()
    checked = 0
    for method, path in operations(browser):
        if path not in PUBLIC:
            url = re.sub(r"\{\w+\}", "00000000-0000-0000-0000-000000000000", path)
            assert browser.request(method, url).status_code == 401, (method, path)
            checked += 1
    assert checked > 15


def test_every_endpoint_with_an_id_hides_other_peoples_data(alice: User, sign_up: SignUp) -> None:
    conversation = alice.start_conversation()
    alice.say(conversation, "secret")
    reply = alice.call("GET", f"/conversations/{conversation}")["messages"][1]
    memory = alice.call("POST", "/memories", 201, MEMORY)
    goal = alice.call("POST", "/goals", 201, {"title": "secret"})
    exercise = alice.call("POST", "/exercises", 201, EXERCISE)
    before = alice.call("GET", "/account/export")

    mallory = sign_up("mallory")
    ids = {
        "conversation_id": conversation,
        "message_id": reply["id"],
        "memory_id": memory["id"],
        "goal_id": goal["id"],
        "exercise_id": exercise["id"],
    }
    checked = 0
    for method, path in operations(mallory.http):
        if "_id}" in path:
            response = mallory.http.request(
                method, path.format(**ids), json=BODIES.get((method, path))
            )
            assert response.status_code == 404, (method, path, response.text)
            checked += 1
    assert checked >= 14
    stolen = MEMORY | {"source_conversation_id": conversation}
    mallory.call("POST", "/memories", 404, stolen)
    for path in ("/conversations", "/memories", "/goals", "/exercises"):
        assert mallory.call("GET", path) == []
    assert "secret" not in str(mallory.call("GET", "/account/export"))
    assert alice.call("GET", "/account/export") == before


@pytest.mark.parametrize("table", ROW_LEVEL_SECURITY_TABLES)
def test_a_forgotten_filter_still_returns_only_own_rows(
    alice: User, sign_up: SignUp, database: Engine, table: str
) -> None:
    for user in (alice, sign_up("bob")):
        user.say(user.start_conversation(), "secret")
        user.call("POST", "/memories", 201, MEMORY)
        user.call("POST", "/goals", 201, {"title": "secret"})
        user.call("POST", "/exercises", 201, EXERCISE)
        user.call("PUT", "/consents/health", 204, {"granted": True})
        user.call("PUT", "/companion", 204, user.call("GET", "/companion"))
    query = text(f"SELECT DISTINCT account_id FROM {table}")
    with database.begin() as connection:
        owners = connection.scalars(query).all()
        assert len(owners) == 2
        connection.execute(text("SET LOCAL ROLE wanger_app"))
        assert connection.scalars(query).all() == []
        connection.execute(
            text("SELECT set_config('app.account_id', :id, true)"), {"id": str(owners[0])}
        )
        assert connection.scalars(query).all() == [owners[0]]


def test_requests_from_other_sites_are_rejected(alice: User) -> None:
    del alice.http.headers["X-Wanger-Client"]
    alice.call("POST", "/conversations", 403, {})


def test_logs_never_contain_private_content(
    capsys: pytest.CaptureFixture[str], sign_up: SignUp
) -> None:
    # `capsys` comes first so that the log handler writes to the captured stream.
    alice = sign_up("alice")
    alice.say(alice.start_conversation(), "a-private-thought")
    alice.call("POST", "/memories", 201, MEMORY | {"content": "a-private-memory"})
    alice.call("POST", "/memories", 422, {"content": "a-private-memory"})
    logs = capsys.readouterr().err
    assert "Request handled" in logs
    for private in ("a-private", "alice", "correct horse"):
        assert private not in logs


def test_large_requests_are_refused(alice: User) -> None:
    response = alice.http.post("/api/memories", content=b"x" * 70_000)
    assert response.status_code == 413
    assert response.json()["error"]["request_id"]


def test_the_database_holds_no_readable_private_text(alice: User, database: Engine) -> None:
    alice.say(alice.start_conversation(), "my-secret-thought")
    alice.call("POST", "/memories", 201, MEMORY | {"content": "my-secret-memory"})
    alice.call("POST", "/goals", 201, {"title": "my-secret-goal", "next_step": "my-secret-step"})
    alice.call("POST", "/exercises", 201, EXERCISE | {"answers": {"worry": "my-secret-worry"}})
    stored = b""
    with database.connect() as connection:
        for table in Base.metadata.sorted_tables:
            for row in connection.execute(text(f"SELECT * FROM {table.name}")):
                stored += b"".join(v if isinstance(v, bytes) else str(v).encode() for v in row)
    assert b"alice" in stored  # proves that the search works
    assert b"my-secret" not in stored
    assert str(alice.call("GET", "/account/export")).count("my-secret") >= 5
