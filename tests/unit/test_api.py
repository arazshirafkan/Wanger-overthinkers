"""HTTP behaviour that must hold without a database, mostly: private content never leaks."""

import json
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, SecretStr

from backend.api.app import create_app
from backend.core.config import AppEnv, Settings

PRIVATE = "my-private-thought"
# Port 1 refuses connections, so the database is reliably unavailable.
UNREACHABLE_DATABASE = SecretStr("postgresql://user:db-password@127.0.0.1:1/none")


class Message(BaseModel):
    length: int


def build_app(env: AppEnv = AppEnv.TEST) -> FastAPI:
    return create_app(Settings(app_env=env, database_url=UNREACHABLE_DATABASE))


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = build_app()

    @app.post("/messages")
    async def receive_message(message: Message) -> None: ...

    with TestClient(app) as test_client:
        yield test_client


def test_live_does_not_need_the_database(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_ready_reports_an_unreachable_database_without_details(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "db-password" not in capsys.readouterr().err


def test_validation_errors_do_not_echo_input(client: TestClient) -> None:
    response = client.post("/messages", json={"length": PRIVATE})
    assert response.status_code == 422
    assert PRIVATE not in response.text
    assert response.json()["error"]["fields"] == [
        {"location": ["body", "length"], "type": "int_parsing"}
    ]


def test_unhandled_errors_are_contained_and_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    app = build_app()

    @app.get("/notes/{note}")
    async def crash(note: str) -> None:
        raise ValueError(f"cannot process {note}")

    with TestClient(app) as client:
        capsys.readouterr()
        response = client.get(f"/notes/{PRIVATE}?q={PRIVATE}")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["request_id"] == response.headers["x-request-id"]

    logs = capsys.readouterr().err
    assert PRIVATE not in logs + response.text
    entries = [json.loads(line) for line in logs.splitlines()]
    crash_entry = next(e for e in entries if e["message"] == "Unhandled error")
    assert crash_entry["exception"] == "ValueError"
    assert crash_entry["request_id"] == error["request_id"]
    access_entry = next(e for e in entries if e["message"] == "Request handled")
    assert (access_entry["route"], access_entry["status"]) == ("/notes/{note}", 500)


def test_unknown_routes_use_the_error_envelope(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_404"


@pytest.mark.parametrize(("env", "status"), [(AppEnv.TEST, 200), (AppEnv.PRODUCTION, 404)])
def test_api_schema_is_not_public_in_production(env: AppEnv, status: int) -> None:
    with TestClient(build_app(env)) as client:
        assert client.get("/openapi.json").status_code == status
