"""Operator commands. They show metadata only, never private content.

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

from sqlalchemy import Connection, create_engine, delete, func, insert, literal, select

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
        "ai_replies_30_days": count(AiUsage.created_at >= month, of=AiUsage),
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
    commands.add_parser("stats")
    commands.add_parser("export-tombstones")
    commands.add_parser("after-restore").add_argument("file", type=Path)
    arguments = parser.parse_args()

    engine = create_engine(Settings().database_url.get_secret_value(), hide_parameters=True)
    with engine.begin() as connection:
        if arguments.command == "after-restore":
            after_restore(connection, json.loads(arguments.file.read_text()))
        else:
            result = stats if arguments.command == "stats" else export_tombstones
            json.dump(result(connection), sys.stdout, indent=2)
            sys.stdout.write("\n")


if __name__ == "__main__":
    main()
