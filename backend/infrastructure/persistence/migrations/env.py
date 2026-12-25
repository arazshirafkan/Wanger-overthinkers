from alembic import context
from sqlalchemy import create_engine

from backend.core.config import Settings
from backend.infrastructure.persistence.models import Base


def run_migrations() -> None:
    settings = Settings()
    engine = create_engine(settings.database_url.get_secret_value(), hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported; set DATABASE_URL and run online.")
run_migrations()
