from sqlalchemy import Engine, text

from backend import maintenance
from tests.conftest import FakeProvider, User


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
