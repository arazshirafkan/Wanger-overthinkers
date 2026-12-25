"""Operator commands. They show metadata only, never private content.

python -m backend.maintenance runtime-user
python -m backend.maintenance stats
python -m backend.maintenance export-tombstones > tombstones.json
python -m backend.maintenance after-restore tombstones.json
"""

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import (
    Connection,
    create_engine,
    delete,
    func,
    insert,
    literal,
    make_url,
    select,
    text,
)

from backend.core.config import Settings
from backend.infrastructure.persistence.models import (
    TOMBSTONE_TABLES,
    Account,
    AccountIdentity,
    AiUsage,
    Base,
    Consent,
    DeletionTombstone,
    LoginSession,
    Message,
    RiskCount,
    TelegramLinkCode,
)


def create_runtime_user(connection: Connection, url: str) -> None:
    """Create or update the login that the app uses: no ownership, only the `wanger_app` role."""
    login = make_url(url)
    if not login.username or not login.password:
        raise SystemExit("DATABASE_URL needs a user name and a password")
    if login.username == connection.scalar(text("SELECT session_user")):
        raise SystemExit("DATABASE_URL and MIGRATION_DATABASE_URL must use different users")
    exists = connection.scalar(
        text("SELECT 1 FROM pg_roles WHERE rolname = :name"), {"name": login.username}
    )
    # DDL takes no parameters, so PostgreSQL itself quotes the values.
    statement = connection.scalar(
        text(
            "SELECT format('%s ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE"
            " NOINHERIT PASSWORD %L', CAST(:verb AS text), CAST(:name AS text),"
            " CAST(:password AS text))"
        ),
        {
            "verb": "ALTER" if exists else "CREATE",
            "name": login.username,
            "password": login.password,
        },
    )
    connection.exec_driver_sql(str(statement).replace("%", "%%"))
    grant = connection.scalar(
        text("SELECT format('GRANT wanger_app TO %I', CAST(:name AS text))"),
        {"name": login.username},
    )
    connection.exec_driver_sql(str(grant).replace("%", "%%"))


def stats(connection: Connection) -> dict[str, object]:
    """Numbers for the closed beta. Aggregates only."""
    month = datetime.now(UTC) - timedelta(days=30)

    def count(*conditions: object, of: type[Base]) -> int:
        query = select(func.count()).select_from(of).where(*conditions)  # type: ignore[arg-type]
        return connection.scalar(query) or 0

    risks = connection.execute(
        select(RiskCount.tier, func.sum(RiskCount.count))
        .where(RiskCount.day >= month.date())
        .group_by(RiskCount.tier)
    )
    cost = connection.scalar(
        select(func.sum(AiUsage.cost_micro_usd)).where(AiUsage.created_at >= month)
    )
    return {
        "active_accounts": count(Account.status == "active", of=Account),
        "messages_30_days": count(Message.created_at >= month, of=Message),
        "rated_helpful": count(Message.rating == 1, of=Message),
        "rated_unhelpful": count(Message.rating == -1, of=Message),
        "ai_replies_30_days": count(
            AiUsage.created_at >= month, AiUsage.purpose == "reply", of=AiUsage
        ),
        "ai_unfinished_30_days": count(
            AiUsage.created_at >= month, AiUsage.settled.is_(False), of=AiUsage
        ),
        "ai_cost_usd_30_days": int(cost or 0) / 1_000_000,
        "risk_screening_30_days": {tier: int(total) for tier, total in risks},
    }


def export_tombstones(connection: Connection) -> list[dict[str, str]]:
    rows = connection.execute(select(DeletionTombstone.table_name, DeletionTombstone.row_id))
    return [{"table": table, "id": str(row_id)} for table, row_id in rows]


def after_restore(connection: Connection, tombstones: list[dict[str, str]]) -> None:
    """Undo what an old backup brought back, before the service accepts traffic."""
    for table_name in TOMBSTONE_TABLES:
        ids = [UUID(t["id"]) for t in tombstones if t["table"] == table_name]
        table = Base.metadata.tables[table_name]
        for start in range(0, len(ids), 1000):
            connection.execute(delete(table).where(table.c.id.in_(ids[start : start + 1000])))
    # The backup may predate a sign-out, an unlink or a withdrawn consent. We cannot know,
    # so people sign in again, link Telegram again, and confirm sensitive memories again.
    connection.execute(delete(LoginSession))
    connection.execute(delete(TelegramLinkCode))
    connection.execute(delete(AccountIdentity).where(AccountIdentity.provider == "telegram"))
    connection.execute(
        insert(Consent).from_select(
            ["account_id", "category", "granted", "wording_version"],
            select(
                Consent.account_id, Consent.category, literal(False), literal("restored-backup")
            ).distinct(),
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m backend.maintenance")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("runtime-user")
    commands.add_parser("stats")
    commands.add_parser("export-tombstones")
    commands.add_parser("after-restore").add_argument("file", type=Path)
    arguments = parser.parse_args()

    settings = Settings()
    engine = create_engine(settings.owner_database_url, hide_parameters=True)
    with engine.begin() as connection:
        if arguments.command == "runtime-user":
            create_runtime_user(connection, settings.database_url.get_secret_value())
        elif arguments.command == "after-restore":
            after_restore(connection, json.loads(arguments.file.read_text()))
        else:
            result = stats if arguments.command == "stats" else export_tombstones
            json.dump(result(connection), sys.stdout, indent=2)
            sys.stdout.write("\n")


if __name__ == "__main__":
    main()
