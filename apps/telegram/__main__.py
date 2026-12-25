import asyncio

from apps.telegram.bot import TelegramBot
from apps.telegram.client import TelegramClient
from backend.core.config import Settings
from backend.core.logging import configure_logging
from backend.services import create_services


async def main() -> None:
    settings = Settings()
    configure_logging(settings.log_level)
    if settings.telegram_bot_token is None:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")
    services = create_services(settings)
    client = TelegramClient(settings.telegram_bot_token.get_secret_value())
    try:
        await TelegramBot(services, client).run()
    finally:
        await client.close()
        await services.close()


if __name__ == "__main__":
    asyncio.run(main())
