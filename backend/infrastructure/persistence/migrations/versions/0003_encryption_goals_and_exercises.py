"""encrypt private text, add goals, exercises and first-run defaults

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Callable
from typing import Any

import sqlalchemy as sa
from alembic import op

from backend.core.config import Settings
from backend.core.crypto import KeyRing, decode_master_key

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

NEW_TABLES = ("account_keys", "goals", "exercises")
BATCH = 1000


def _convert(table: str, column: str, new_type: str, convert: Callable[[Any], object]) -> None:
    connection = op.get_bind()
    op.execute(f"ALTER TABLE {table} ADD COLUMN converted {new_type}")
    rows = connection.execute(
        sa.text(f"SELECT id, account_id, {column} FROM {table}"),  # noqa: S608 - fixed names
    ).all()
    for start in range(0, len(rows), BATCH):
        connection.execute(
            sa.text(f"UPDATE {table} SET converted = :value WHERE id = :id"),  # noqa: S608
            [{"id": row[0], "value": convert(row)} for row in rows[start : start + BATCH]],
        )
    op.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    op.execute(f"ALTER TABLE {table} RENAME COLUMN converted TO {column}")
    if column != "title":
        op.alter_column(table, column, nullable=False)


def _key_ring() -> KeyRing:
    return KeyRing(decode_master_key(Settings().data_encryption_key.get_secret_value()))


def _account_column() -> sa.Column[object]:
    return sa.Column("account_id", sa.Uuid(), nullable=False)


def _id_column() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created_column() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def _account_reference(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["account_id"],
        ["accounts.id"],
        name=op.f(f"fk_{table}_account_id_accounts"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "account_keys",
        _account_column(),
        sa.Column("wrapped_key", sa.LargeBinary(), nullable=False),
        _account_reference("account_keys"),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_account_keys")),
    )
    op.create_table(
        "goals",
        _id_column(),
        _account_column(),
        sa.Column("title", sa.LargeBinary(), nullable=False),
        sa.Column("next_step", sa.LargeBinary(), nullable=False),
        sa.Column("status", sa.String(), server_default="open", nullable=False),
        sa.Column(
            "share_with_assistant", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        _created_column(),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('open', 'done', 'dropped')", name=op.f("ck_goals_status_valid")
        ),
        _account_reference("goals"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_goals")),
    )
    op.create_index(op.f("ix_goals_account_id"), "goals", ["account_id"])
    op.create_table(
        "exercises",
        _id_column(),
        _account_column(),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("answers", sa.LargeBinary(), nullable=False),
        sa.Column("tension_before", sa.Integer(), nullable=True),
        sa.Column("tension_after", sa.Integer(), nullable=True),
        _created_column(),
        sa.CheckConstraint(
            "tension_before BETWEEN 0 AND 10", name=op.f("ck_exercises_before_valid")
        ),
        sa.CheckConstraint("tension_after BETWEEN 0 AND 10", name=op.f("ck_exercises_after_valid")),
        _account_reference("exercises"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercises")),
    )
    op.create_index(op.f("ix_exercises_account_id"), "exercises", ["account_id"])
    op.add_column(
        "profiles",
        sa.Column("default_role", sa.String(), server_default="listener", nullable=False),
    )
    op.add_column(
        "profiles",
        sa.Column("default_techniques", sa.ARRAY(sa.String()), server_default="{}", nullable=False),
    )
    op.add_column(
        "profiles",
        sa.Column("onboarded", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "conversations",
        sa.Column("is_open_checkin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "ai_usage", sa.Column("purpose", sa.String(), server_default="reply", nullable=False)
    )

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON goals, exercises TO wanger_app")
    # A data key is never changed, and goes only with its account.
    op.execute("GRANT SELECT, INSERT ON account_keys TO wanger_app")
    for table in NEW_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY own_rows ON {table} TO wanger_app
            USING (account_id = NULLIF(current_setting('app.account_id', true), '')::uuid)
        """)
    for table in ("goals", "exercises"):
        op.execute(f"""
            CREATE TRIGGER record_deletion AFTER DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION record_deletion()
        """)

    connection = op.get_bind()
    accounts = list(connection.execute(sa.text("SELECT id FROM accounts")).scalars())
    keys = _key_ring()
    wrapped = {account: keys.new_wrapped_key(account) for account in accounts}
    if wrapped:
        connection.execute(
            sa.text("INSERT INTO account_keys (account_id, wrapped_key) VALUES (:id, :key)"),
            [{"id": account, "key": key} for account, key in wrapped.items()],
        )
    ciphers = {account: keys.cipher(account, key) for account, key in wrapped.items()}

    def encrypt(row: Any) -> bytes:
        return ciphers[row[1]].encrypt(row[2])

    # An empty title becomes NULL, so that "has no title yet" stays visible.
    _convert("conversations", "title", "bytea", lambda row: encrypt(row) if row[2] else None)
    _convert("messages", "content", "bytea", encrypt)
    _convert("memories", "content", "bytea", encrypt)


def downgrade() -> None:
    connection = op.get_bind()
    keys = _key_ring()
    rows = connection.execute(sa.text("SELECT account_id, wrapped_key FROM account_keys"))
    ciphers = {account: keys.cipher(account, bytes(key)) for account, key in rows}
    for table, column in (
        ("conversations", "title"),
        ("messages", "content"),
        ("memories", "content"),
    ):
        _convert(
            table,
            column,
            "varchar",
            lambda row: "" if row[2] is None else ciphers[row[1]].decrypt(bytes(row[2])),
        )
    op.execute("ALTER TABLE conversations ALTER COLUMN title SET DEFAULT ''")
    op.alter_column("conversations", "title", nullable=False)
    op.drop_column("ai_usage", "purpose")
    op.drop_column("conversations", "is_open_checkin")
    for column in ("onboarded", "default_techniques", "default_role"):
        op.drop_column("profiles", column)
    for table in NEW_TABLES[::-1]:
        op.drop_table(table)
