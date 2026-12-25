"""Application settings, read from the environment and validated at startup."""

import ipaddress
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class SignupMode(StrEnum):
    OPEN = "open"
    INVITE = "invite"
    CLOSED = "closed"


def _is_self_hosted(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    # Names without a dot only resolve inside this machine or its container network.
    if (host and "." not in host) or host == "host.docker.internal":
        return True
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return False


class Settings(BaseSettings):
    # hide_input_in_errors: a malformed secret must not end up in a startup traceback.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # No default: a deployment that forgets APP_ENV must not silently run as development.
    app_env: AppEnv
    app_name: str = "Wanger Overthinkers"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr
    # Directory of the built web client. When set, the API serves it on the same origin.
    web_dist: Path | None = None

    # Closed unless chosen: a new deployment must not accept strangers by accident.
    signup_mode: SignupMode = SignupMode.CLOSED
    signup_invite_code: SecretStr | None = None

    # "demo" is scripted, free and offline. "openai_compatible" covers Ollama and similar.
    ai_provider: Literal["demo", "openai_compatible"] = "demo"
    ai_base_url: str | None = None
    ai_model: str | None = None
    ai_api_key: SecretStr | None = None
    ai_input_usd_per_million: float | None = Field(default=None, ge=0)
    ai_output_usd_per_million: float | None = Field(default=None, ge=0)
    ai_monthly_budget_usd: float = Field(default=0, ge=0)
    ai_daily_replies_per_account: int = Field(default=100, ge=0)

    telegram_bot_token: SecretStr | None = None
    telegram_bot_username: str | None = None

    @field_validator("log_level", mode="before")
    @classmethod
    def _uppercase_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: SecretStr) -> SecretStr:
        scheme, separator, rest = value.get_secret_value().partition("://")
        if not separator or scheme not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql://...)")
        return SecretStr(f"postgresql+psycopg://{rest}")

    @property
    def ai_is_self_hosted(self) -> bool:
        return self.ai_provider == "demo" or _is_self_hosted(self.ai_base_url or "")

    @model_validator(mode="after")
    def _check_combinations(self) -> Self:
        if self.signup_mode is SignupMode.INVITE and not self.signup_invite_code:
            raise ValueError("SIGNUP_MODE=invite needs SIGNUP_INVITE_CODE")
        if self.ai_provider == "openai_compatible":
            if not (self.ai_base_url and self.ai_model):
                raise ValueError("AI_PROVIDER=openai_compatible needs AI_BASE_URL and AI_MODEL")
            if not _is_self_hosted(self.ai_base_url):
                # An unknown price is not a price of zero.
                if self.ai_input_usd_per_million is None or self.ai_output_usd_per_million is None:
                    raise ValueError(
                        "A hosted AI provider needs AI_INPUT_USD_PER_MILLION and "
                        "AI_OUTPUT_USD_PER_MILLION, even if they are 0"
                    )
                if not self.ai_base_url.startswith("https://"):
                    raise ValueError("A hosted AI provider needs an https:// AI_BASE_URL")
        return self
