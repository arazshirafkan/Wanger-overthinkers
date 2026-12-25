import pytest
from pydantic import SecretStr, ValidationError

from backend.core.config import AppEnv, Settings


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.chdir(str(tmp_path))  # ignore the developer's own .env
    for name in ("APP_ENV", "DATABASE_URL", "LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_is_normalized_to_the_psycopg_driver(scheme: str) -> None:
    settings = Settings(app_env=AppEnv.TEST, database_url=SecretStr(f"{scheme}://u:p@host/db"))
    assert settings.database_url.get_secret_value() == "postgresql+psycopg://u:p@host/db"


def test_invalid_database_url_error_does_not_reveal_the_value() -> None:
    with pytest.raises(ValidationError) as error:
        Settings(app_env=AppEnv.TEST, database_url=SecretStr("mysql://u:hunter2@host/db"))
    assert "hunter2" not in str(error.value)


def test_environment_and_database_are_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")  # as in a freshly copied .env.example
    with pytest.raises(ValidationError) as error:
        Settings()
    assert {e["loc"][0] for e in error.value.errors()} == {"app_env", "database_url"}


def test_log_level_is_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "debug")
    settings = Settings(app_env=AppEnv.TEST, database_url=SecretStr("postgresql://host/db"))
    assert settings.log_level == "DEBUG"
