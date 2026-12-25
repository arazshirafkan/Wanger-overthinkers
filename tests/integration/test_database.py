import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.crypto import Cipher
from backend.infrastructure.persistence.encryption import use_cipher
from backend.infrastructure.persistence.models import (
    ROW_LEVEL_SECURITY_TABLES,
    TOMBSTONE_TABLES,
    Account,
    AccountIdentity,
    Base,
    Conversation,
    Memory,
    Message,
)

# Tables with an account_id that sign-in or limits must read without knowing the account.
NOT_PRIVATE = {
    "account_identities",
    "password_credentials",
    "sessions",
    "telegram_link_codes",
    "ai_usage",
}


def test_migrations_match_the_models(database: Engine, alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migrations_can_be_rolled_back(database: Engine, alembic_config: Config) -> None:
    try:
        command.downgrade(alembic_config, "base")
        assert inspect(database).get_table_names() == ["alembic_version"]
    finally:
        command.upgrade(alembic_config, "head")


def test_every_private_table_has_row_level_security(database: Engine) -> None:
    private = {t.name for t in Base.metadata.sorted_tables if "account_id" in t.columns}
    assert private - NOT_PRIVATE == set(ROW_LEVEL_SECURITY_TABLES)
    with database.connect() as connection:
        protected = set(
            connection.scalars(
                text(
                    "SELECT tablename FROM pg_policies p JOIN pg_class c ON c.relname = p.tablename"
                    " WHERE p.policyname = 'own_rows' AND c.relrowsecurity"
                )
            )
        )
        triggers = set(
            connection.scalars(
                text("SELECT tgrelid::regclass::text FROM pg_trigger WHERE tgname = :name"),
                {"name": "record_deletion"},
            )
        )
    assert protected == set(ROW_LEVEL_SECURITY_TABLES)
    assert triggers == set(TOMBSTONE_TABLES)


def test_one_external_login_cannot_belong_to_two_accounts(database: Engine) -> None:
    with Session(database) as session, use_cipher(Cipher(b"k" * 32)):
        first, second = Account(), Account()
        session.add_all([first, second])
        session.flush()
        session.add(AccountIdentity(account_id=first.id, provider="example", subject="1"))
        session.flush()
        session.add(AccountIdentity(account_id=second.id, provider="example", subject="1"))
        with pytest.raises(IntegrityError):
            session.flush()


def test_the_database_rejects_a_message_in_someone_elses_conversation(database: Engine) -> None:
    with Session(database) as session, use_cipher(Cipher(b"k" * 32)):
        first, second = Account(), Account()
        session.add_all([first, second])
        session.flush()
        conversation = Conversation(account_id=first.id)
        session.add(conversation)
        session.flush()
        session.add(
            Message(
                conversation_id=conversation.id, account_id=second.id, author="user", content="x"
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()


def test_the_database_rejects_a_sensitive_memory_without_consent(database: Engine) -> None:
    with Session(database) as session, use_cipher(Cipher(b"k" * 32)):
        account = Account()
        session.add(account)
        session.flush()
        session.add(
            Memory(
                account_id=account.id,
                kind="user_statement",
                content="x",
                confidence="high",
                sensitive_category="health",
            )
        )
        with pytest.raises(IntegrityError, match="sensitive_needs_consent"):
            session.flush()


def test_existing_text_is_encrypted_by_the_migration_and_back(
    database: Engine, alembic_config: Config
) -> None:
    def titles() -> list[object]:
        with database.connect() as connection:
            query = text("SELECT title FROM conversations ORDER BY created_at")
            return list(connection.scalars(query))

    try:
        command.downgrade(alembic_config, "0002")
        with database.begin() as connection:
            account = connection.scalar(text("INSERT INTO accounts DEFAULT VALUES RETURNING id"))
            for title, age in (("راز", 2), ("", 1)):
                connection.execute(
                    text(
                        "INSERT INTO conversations (account_id, title, created_at)"
                        " VALUES (:account, :title, now() - make_interval(hours => :age))"
                    ),
                    {"account": account, "title": title, "age": age},
                )
        command.upgrade(alembic_config, "head")
        encrypted, empty = titles()
        assert isinstance(encrypted, bytes)
        assert "راز".encode() not in encrypted
        assert empty is None
        command.downgrade(alembic_config, "0002")
        assert titles() == ["راز", ""]
    finally:
        command.upgrade(alembic_config, "head")
