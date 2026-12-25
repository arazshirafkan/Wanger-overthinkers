"""Warns the operator on Telegram when the service or the backups stop. Free, no extra host.

It cannot report that the whole machine is down; docs/operations/operations.md covers that.
"""

import asyncio
import logging
import time
from pathlib import Path

import httpx2

from apps.telegram.client import TelegramClient, TelegramError
from backend.core.config import Settings
from backend.core.logging import configure_logging

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 60
FAILURES_BEFORE_ALERT = 3
MAX_BACKUP_AGE_SECONDS = 26 * 3600


class Monitor:
    def __init__(
        self, http: httpx2.AsyncClient, telegram: TelegramClient, settings: Settings, operator: int
    ) -> None:
        self._http, self._telegram, self._operator = http, telegram, operator
        self._url, self._backups = settings.monitor_url, settings.backup_dir
        self._failures = {"service": 0, "backup": 0}
        self._alerted: set[str] = set()

    async def run(self) -> None:
        while True:
            await self.check()
            await asyncio.sleep(INTERVAL_SECONDS)

    async def check(self) -> None:
        await self._report("service", await self._service_works())
        if self._backups:
            await self._report("backup", self._backup_is_recent(self._backups))

    async def _service_works(self) -> bool:
        try:
            return (await self._http.get(self._url)).status_code == 200
        except httpx2.HTTPError:
            return False

    @staticmethod
    def _backup_is_recent(directory: Path) -> bool:
        newest = max((f.stat().st_mtime for f in directory.glob("*.dump")), default=0)
        return time.time() - newest < MAX_BACKUP_AGE_SECONDS

    async def _report(self, name: str, works: bool) -> None:
        self._failures[name] = 0 if works else self._failures[name] + 1
        if works and name in self._alerted:
            text = f"✅ Wanger: {name} works again."
        elif self._failures[name] >= FAILURES_BEFORE_ALERT and name not in self._alerted:
            text = f"⚠️ Wanger: {name} problem. See docs/operations/operations.md."
        else:
            return
        try:
            await self._telegram.send(self._operator, text)
        except TelegramError:
            logger.warning("The operator could not be told; trying again")
            return
        self._alerted ^= {name}


async def main() -> None:
    settings = Settings()
    configure_logging(settings.log_level)
    if settings.telegram_bot_token is None or settings.operator_telegram_id is None:
        raise SystemExit("The monitor needs TELEGRAM_BOT_TOKEN and OPERATOR_TELEGRAM_ID")
    telegram = TelegramClient(settings.telegram_bot_token.get_secret_value())
    async with httpx2.AsyncClient(timeout=10) as http:
        await Monitor(http, telegram, settings, settings.operator_telegram_id).run()


if __name__ == "__main__":
    asyncio.run(main())
