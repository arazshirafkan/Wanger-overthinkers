"""Application settings, read from the environment and validated at startup."""

import ipaddress
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.core.crypto import decode_master_key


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
    # The runtime user. Must not own the tables; see backend/maintenance.py runtime-user.
    database_url: SecretStr
    # The owner, for migrations and maintenance only. Defaults to DATABASE_URL.
    migration_database_url: SecretStr | None = None
    # Encrypts conversations and memories. If it is lost, they are lost.
    data_encryption_key: SecretStr
    # Directory of the built web client. When set, the API serves it on the same origin.
    web_dist: Path | None = None

    # Closed unless chosen: a new deployment must not accept strangers by accident.
    signup_mode: SignupMode = SignupMode.CLOSED
    signup_invite_code: SecretStr | None = None
    # Who approved the release, e.g. "safety,privacy,security". See docs/roadmap/roadmap.md.
    release_approvals: str = ""
    # Shown in the privacy notice.
    operator_contact: str | None = None

    # "demo" is scripted, free and offline. "openai_compatible" covers Ollama and similar.
    ai_provider: Literal["demo", "openai_compatible"] = "demo"
    ai_base_url: str | None = None
    ai_model: str | None = None
    ai_api_key: SecretStr | None = None
    ai_input_usd_per_million: float | None = Field(default=None, ge=0)
    ai_output_usd_per_million: float | None = Field(default=None, ge=0)
    # For models that "think" before answering. "none" turns that off where it is supported.
    ai_reasoning_effort: Literal["none", "low", "medium", "high"] | None = None
    ai_monthly_budget_usd: float = Field(default=0, ge=0)
    ai_daily_replies_per_account: int = Field(default=100, ge=0)

    telegram_bot_token: SecretStr | None = None
    telegram_bot_username: str | None = None
    # The bot warns this Telegram user when the service stops answering.
    operator_telegram_id: int | None = None
    # Alerts also when the newest backup in this directory is too old.
    backup_dir: Path | None = None
    monitor_url: str = "http://localhost:8000/health/ready"

    @field_validator("log_level", mode="before")
    @classmethod
    def _uppercase_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("data_encryption_key")
    @classmethod
    def _check_key(cls, value: SecretStr) -> SecretStr:
        decode_master_key(value.get_secret_value())
        return value

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        scheme, separator, rest = value.get_secret_value().partition("://")
        if not separator or scheme not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql://...)")
        return SecretStr(f"postgresql+psycopg://{rest}")

    @property
    def is_release_approved(self) -> bool:
        approvals = {part.strip() for part in self.release_approvals.split(",")}
        return {"safety", "privacy", "security"} <= approvals

    @property
    def owner_database_url(self) -> str:
        return (self.migration_database_url or self.database_url).get_secret_value()

    @property
    def ai_is_self_hosted(self) -> bool:
        return self.ai_provider == "demo" or _is_self_hosted(self.ai_base_url or "")

    @model_validator(mode="after")
    def _check_combinations(self) -> Self:
        if self.signup_mode is SignupMode.INVITE and not self.signup_invite_code:
            raise ValueError("SIGNUP_MODE=invite needs SIGNUP_INVITE_CODE")
        is_public = self.app_env is AppEnv.PRODUCTION and self.signup_mode is SignupMode.OPEN
        if is_public and not self.is_release_approved:
            raise ValueError(
                "Open sign-up in production needs RELEASE_APPROVALS=safety,privacy,security. "
                "Set it only after those reviews by qualified people."
            )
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
