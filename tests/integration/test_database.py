import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.app import create_app
from backend.core.config import Settings
from backend.infrastructure.persistence.models import Account, AccountIdentity


def test_migrations_match_the_models(database: Engine, alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migrations_can_be_rolled_back(database: Engine, alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    assert inspect(database).get_table_names() == ["alembic_version"]


def test_ready_when_the_database_answers(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_one_external_login_cannot_belong_to_two_accounts(database: Engine) -> None:
    with Session(database) as session:
        first, second = Account(), Account()
        session.add_all([first, second])
        session.flush()
        session.add(AccountIdentity(account_id=first.id, provider="example", subject="1"))
        session.flush()
        session.add(AccountIdentity(account_id=second.id, provider="example", subject="1"))
        with pytest.raises(IntegrityError):
            session.flush()


def test_deleting_an_account_deletes_its_identities(database: Engine) -> None:
    with Session(database) as session:
        account = Account()
        session.add(account)
        session.flush()
        session.add(AccountIdentity(account_id=account.id, provider="example", subject="1"))
        session.flush()
        session.delete(account)
        session.flush()
        assert session.scalar(select(func.count()).select_from(AccountIdentity)) == 0


def test_account_status_is_constrained(database: Engine) -> None:
    with Session(database) as session:
        session.add(Account(status="unknown"))
        with pytest.raises(IntegrityError):
            session.flush()
