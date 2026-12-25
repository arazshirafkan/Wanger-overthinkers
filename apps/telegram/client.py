from typing import Any

import httpx2

MAX_TEXT = 4096
POLL_SECONDS = 50


class TelegramError(Exception):
    """Never carries the original error: its text contains the URL, and so the bot token."""


class TelegramClient:
    def __init__(self, token: str, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        self._http = httpx2.AsyncClient(
            base_url=f"https://api.telegram.org/bot{token}/",
            timeout=POLL_SECONDS + 10,
            transport=transport,
        )

    async def _call(self, method: str, **parameters: object) -> Any:
        try:
            response = await self._http.post(method, json=parameters)
            body = response.json()
        except (httpx2.HTTPError, ValueError) as error:
            raise TelegramError(type(error).__name__) from None
        if not isinstance(body, dict) or not body.get("ok"):
            raise TelegramError(f"{method} was refused with HTTP {response.status_code}")
        return body["result"]

    async def updates(self, offset: int) -> list[dict[str, Any]]:
        result = await self._call(
            "getUpdates", offset=offset, timeout=POLL_SECONDS, allowed_updates=["message"]
        )
        return list(result)

    async def send(self, chat_id: int, text: str) -> None:
        # Telegram counts UTF-16 units; half the limit is safe for any text.
        for start in range(0, len(text), MAX_TEXT // 2):
            await self._call("sendMessage", chat_id=chat_id, text=text[start : start + 2048])

    async def show_typing(self, chat_id: int) -> None:
        await self._call("sendChatAction", chat_id=chat_id, action="typing")

    async def close(self) -> None:
        await self._http.aclose()
