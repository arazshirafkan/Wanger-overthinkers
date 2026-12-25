"""Telegram client. Long polling, so it needs neither a public address nor a paid host."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from apps.telegram.client import TelegramClient, TelegramError
from apps.telegram.texts import TEXTS
from backend.core.rate_limit import RateLimiter
from backend.core.types import Locale
from backend.infrastructure.persistence.companions import start_checkin
from backend.infrastructure.persistence.conversations import (
    add_message,
    latest_conversation,
    new_conversation,
)
from backend.infrastructure.persistence.models import Profile
from backend.modules.ai import LimitReachedError, ProviderError
from backend.modules.conversation import NothingToAnswerError, ReplyText, SafetyNotice
from backend.modules.safety import RiskTier, assess, format_resources, resources_for
from backend.services import Services

logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 8000
CHECKIN_INTERVAL_SECONDS = 300
RETRY_SECONDS = 5
# Per Telegram user. Enough for a lively chat, and too few to occupy a small machine.
MESSAGES_PER_MINUTE = 10


class TelegramBot:
    def __init__(self, services: Services, client: TelegramClient) -> None:
        self._services = services
        self._client = client
        self._limiter = RateLimiter()
        self._last_in_chat: dict[object, asyncio.Task[None]] = {}

    async def run(self) -> None:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._poll(tasks))
            tasks.create_task(self._send_checkins_forever())

    async def _poll(self, tasks: asyncio.TaskGroup) -> None:
        offset = 0
        while True:
            try:
                updates = await self._client.updates(offset)
            except TelegramError:
                logger.warning("Telegram polling failed", exc_info=True)
                await asyncio.sleep(RETRY_SECONDS)
                continue
            for update in updates:
                offset = max(offset, update["update_id"] + 1)
                self.enqueue(update, tasks)

    def enqueue(self, update: dict[str, Any], tasks: asyncio.TaskGroup) -> None:
        """In order within a chat, in parallel across chats: a slow reply delays nobody else."""
        chat = update.get("message", {}).get("chat", {}).get("id")
        task = tasks.create_task(self._handle_after(self._last_in_chat.get(chat), update))
        self._last_in_chat[chat] = task

        def forget(done: asyncio.Task[None]) -> None:
            if self._last_in_chat.get(chat) is done:
                del self._last_in_chat[chat]

        task.add_done_callback(forget)

    async def _handle_after(
        self, previous: asyncio.Task[None] | None, update: dict[str, Any]
    ) -> None:
        if previous:
            await asyncio.wait([previous])
        try:
            await self.handle(update)
        except Exception:
            # One bad update must not stop the bot. The log has no message content.
            logger.exception("Telegram update failed")

    async def handle(self, update: dict[str, Any]) -> None:
        message = update.get("message") or {}
        chat, sender = message.get("chat") or {}, message.get("from") or {}
        # Private chats only: in a group, others would read the replies.
        if chat.get("type") != "private" or "id" not in sender:
            return
        chat_id, user_id = int(chat["id"]), int(sender["id"])
        wait = self._limiter.wait_seconds(str(user_id), limit=MESSAGES_PER_MINUTE, seconds=60)
        account_id = await self._services.accounts.account_for_telegram(user_id)
        locale, country = Locale.EN, None
        if account_id:
            async with self._services.database.account(account_id) as session:
                profile = await session.get_one(Profile, account_id)
                locale, country = Locale(profile.locale), profile.country
        elif str(sender.get("language_code", "")).startswith("fa"):
            locale = Locale.FA
        texts = TEXTS[locale]

        text = str(message.get("text") or "").strip()
        command, _, argument = text.partition(" ")
        argument = argument.strip()
        if wait:
            # Help lines are never limited. Everything else gets one notice, then silence.
            is_urgent = command == "/help" or assess(text) is not RiskTier.NONE
            if is_urgent:
                reply = format_resources(resources_for(country, locale))
            elif not self._limiter.wait_seconds(f"notice:{user_id}", limit=1, seconds=60):
                reply = texts["slow_down"]
            else:
                return
        elif command == "/start" and argument:
            username = await self._services.accounts.peek_telegram_code(argument)
            reply = (
                texts["confirm"].format(username=username, code=argument)
                if username
                else texts["bad_code"]
            )
        elif command == "/link":
            linked = await self._services.accounts.link_telegram(argument, user_id)
            reply = texts["linked" if linked else "bad_code"]
        elif command == "/help":
            resources = format_resources(resources_for(country, locale))
            reply = texts["help"].format(resources=resources)
        elif account_id is None:
            reply = texts["welcome"]
            # Someone in crisis should get help lines even without an account.
            if assess(text) is not RiskTier.NONE:
                reply = f"{format_resources(resources_for(None, locale))}\n\n{reply}"
        elif command == "/unlink":
            await self._services.accounts.unlink_telegram(account_id)
            reply = texts["unlinked"]
        elif command == "/new":
            async with self._services.database.account(account_id) as session:
                await new_conversation(session, account_id)
            reply = texts["new"]
        elif not text or command == "/start":
            reply = texts["text_only"] if not text else texts["linked"]
        elif len(text) > MAX_MESSAGE_LENGTH:
            reply = texts["too_long"]
        else:
            reply = await self._answer(account_id, chat_id, text, texts, country, locale)
        await self._client.send(chat_id, reply)

    async def _answer(
        self,
        account_id: UUID,
        chat_id: int,
        text: str,
        texts: dict[str, str],
        country: str | None,
        locale: Locale,
    ) -> str:
        async with self._services.database.account(account_id) as session:
            conversation = await latest_conversation(session, account_id)
            if conversation is None:
                conversation = await new_conversation(session, account_id)
            await add_message(session, conversation, "user", text)
            conversation_id = conversation.id
        try:
            await self._client.show_typing(chat_id)
        except TelegramError:
            logger.info("Typing indicator failed")

        reply = ""
        tier = RiskTier.NONE
        try:
            async for part in self._services.conversations.reply(account_id, conversation_id):
                if isinstance(part, ReplyText):
                    reply += part.text
                elif isinstance(part, SafetyNotice):
                    tier = part.tier
        except LimitReachedError:
            reply = texts["limit"]
        except ProviderError:
            reply = texts["failed"]
        except NothingToAnswerError:
            reply = reply or texts["failed"]
        # The fixed crisis replies already list help lines.
        if tier is RiskTier.ELEVATED or (tier is RiskTier.CRISIS and "•" not in reply):
            reply = f"{reply.strip()}\n\n{format_resources(resources_for(country, locale))}"
        return reply

    async def _send_checkins_forever(self) -> None:
        while True:
            try:
                await self.send_checkins()
            except Exception:
                logger.exception("Sending check-ins failed")
            await asyncio.sleep(CHECKIN_INTERVAL_SECONDS)

    async def send_checkins(self) -> None:
        now = self._services.now()
        for account_id, telegram_user_id in await self._services.accounts.telegram_links():
            async with self._services.database.account(account_id) as session:
                started = await start_checkin(session, account_id, now, for_telegram=True)
                if started is None:
                    continue
                text = started[1]
            # Claimed before sending: missing one is better than sending it repeatedly.
            try:
                await self._client.send(telegram_user_id, text)
            except TelegramError:
                logger.warning("A check-in could not be delivered")
