import pytest
from pydantic import SecretStr, ValidationError

from backend.core.config import AppEnv, Settings, SignupMode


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


def ai_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "test",
        "database_url": "postgresql://host/db",
        "ai_provider": "openai_compatible",
        "ai_model": "m",
    }
    return Settings.model_validate(values | overrides)


def test_defaults_cost_nothing_and_accept_nobody() -> None:
    settings = Settings(app_env=AppEnv.TEST, database_url=SecretStr("postgresql://host/db"))
    assert settings.ai_provider == "demo"
    assert settings.ai_monthly_budget_usd == 0
    assert settings.signup_mode is SignupMode.CLOSED


@pytest.mark.parametrize(
    "url", ["http://localhost:11434/v1", "http://ollama:11434/v1", "http://192.168.1.5:8080/v1"]
)
def test_a_self_hosted_model_needs_no_price(url: str) -> None:
    assert ai_settings(ai_base_url=url).ai_is_self_hosted


def test_a_hosted_model_needs_a_price_and_encryption() -> None:
    price = {"ai_input_usd_per_million": 1, "ai_output_usd_per_million": 2}
    with pytest.raises(ValidationError, match="AI_INPUT_USD_PER_MILLION"):
        ai_settings(ai_base_url="https://ai.example.com/v1")
    with pytest.raises(ValidationError, match="https"):
        ai_settings(ai_base_url="http://ai.example.com/v1", **price)
    assert not ai_settings(ai_base_url="https://ai.example.com/v1", **price).ai_is_self_hosted
