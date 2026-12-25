import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import ProgrammingError

from backend import maintenance
from backend.api.app import create_app
from backend.core.config import AppEnv, Settings
from backend.services import create_services
from tests.conftest import PASSWORD, FakeProvider, User


def test_a_restored_backup_does_not_revive_deleted_data(
    alice: User, provider: FakeProvider, database: Engine
) -> None:
    kept, deleted = alice.start_conversation(), alice.start_conversation()
    alice.say(kept, "keep me")
    alice.call("PUT", "/consents/health", 204, {"granted": True})
    memory = {"content": "asthma", "sensitivity": "sensitive", "sensitive_category": "health"}
    alice.call("POST", "/memories", 201, memory)
    alice.call("DELETE", f"/conversations/{deleted}", 204)

    with database.begin() as connection:
        tombstones = maintenance.export_tombstones(connection)
        # What restoring an older backup would do.
        connection.execute(
            text("INSERT INTO conversations (id, account_id) SELECT :id, account_id FROM profiles"),
            {"id": deleted},
        )
        maintenance.after_restore(connection, tombstones)
        ids = {str(i) for i in connection.scalars(text("SELECT id FROM conversations"))}
        latest = connection.scalar(
            text("SELECT granted FROM consents ORDER BY position DESC LIMIT 1")
        )
    assert ids == {kept}
    assert latest is False
    assert alice.http.get("/api/account").status_code == 401


def test_stats_are_aggregates(alice: User, database: Engine) -> None:
    alice.say(alice.start_conversation(), "something private")
    with database.connect() as connection:
        result = maintenance.stats(connection)
    assert result["active_accounts"] == 1
    assert result["messages_30_days"] == 2
    assert "private" not in str(result)
    assert "alice" not in str(result)


def test_the_runtime_user_can_run_the_app_but_not_bypass_the_rules(
    settings: Settings, provider: FakeProvider, database: Engine
) -> None:
    owner = make_url(settings.database_url.get_secret_value())
    login = owner.set(username="wanger_runtime_test", password="p'a%s\"s")  # noqa: S106
    url = login.render_as_string(hide_password=False)
    with database.begin() as connection:
        maintenance.create_runtime_user(connection, url)
        maintenance.create_runtime_user(connection, url)  # repeating is safe
    runtime = settings.model_copy(update={"database_url": SecretStr(url)})
    services = create_services(runtime, provider)
    with TestClient(create_app(runtime, services), headers={"X-Wanger-Client": "test"}) as http:
        body = {"username": "carol", "password": PASSWORD, "is_adult": True, "country": "IR"}
        assert http.post("/api/auth/sign-up", json=body).status_code == 201
        user = User(http, "carol", "")
        assert user.say(user.start_conversation(), "hello")[-1][0] == "saved"
        assert user.call("GET", "/account")["country"] == "IR"
        user.call("POST", "/account/delete", 204, {"password": PASSWORD})
        assert http.portal is not None
        assert http.portal.call(services.database.can_bypass_rules) is False

    engine = create_engine(url)
    with engine.connect() as connection, pytest.raises(ProgrammingError):
        connection.execute(text("SELECT * FROM messages"))
    engine.dispose()


def test_production_refuses_a_database_superuser(
    settings: Settings, provider: FakeProvider, database: Engine
) -> None:
    production = settings.model_copy(update={"app_env": AppEnv.PRODUCTION})
    services = create_services(production, provider)
    app = create_app(production, services)
    with pytest.raises(RuntimeError, match="superuser"), TestClient(app):
        pass
    asyncio.run(services.close())
