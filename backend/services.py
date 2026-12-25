"""Wires the application together. Used by the API and by the Telegram process."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx2

from backend.core.config import Settings
from backend.core.crypto import KeyRing, decode_master_key
from backend.infrastructure.ai.demo import DemoProvider
from backend.infrastructure.ai.openai_compatible import OpenAiCompatibleProvider
from backend.infrastructure.persistence.accounts import AccountStore
from backend.infrastructure.persistence.conversations import DatabaseConversationStore
from backend.infrastructure.persistence.database import Database
from backend.infrastructure.persistence.usage import DatabaseUsageLedger
from backend.modules.ai import AiGateway, AiProvider, Pricing
from backend.modules.conversation import ConversationService


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Services:
    settings: Settings
    database: Database
    accounts: AccountStore
    gateway: AiGateway
    conversations: ConversationService
    http: httpx2.AsyncClient
    now: Callable[[], datetime] = _utc_now

    async def close(self) -> None:
        await self.http.aclose()
        await self.database.close()


def create_services(settings: Settings, provider: AiProvider | None = None) -> Services:
    database = Database(
        settings.database_url.get_secret_value(),
        KeyRing(decode_master_key(settings.data_encryption_key.get_secret_value())),
    )
    # Local models can take a while to load before the first token.
    http = httpx2.AsyncClient(timeout=httpx2.Timeout(110, connect=10))
    gateway = AiGateway(
        provider=provider or _create_provider(settings, http),
        ledger=DatabaseUsageLedger(
            database,
            monthly_budget_usd=settings.ai_monthly_budget_usd,
            daily_replies_per_account=settings.ai_daily_replies_per_account,
        ),
        pricing=Pricing(
            input=settings.ai_input_usd_per_million or 0,
            output=settings.ai_output_usd_per_million or 0,
        ),
    )
    return Services(
        settings=settings,
        database=database,
        accounts=AccountStore(database),
        gateway=gateway,
        conversations=ConversationService(DatabaseConversationStore(database), gateway),
        http=http,
    )


def _create_provider(settings: Settings, http: httpx2.AsyncClient) -> AiProvider:
    if settings.ai_provider == "openai_compatible" and settings.ai_base_url and settings.ai_model:
        return OpenAiCompatibleProvider(
            http,
            base_url=settings.ai_base_url,
            model=settings.ai_model,
            api_key=settings.ai_api_key.get_secret_value() if settings.ai_api_key else None,
            reasoning_effort=settings.ai_reasoning_effort,
        )
    return DemoProvider()
