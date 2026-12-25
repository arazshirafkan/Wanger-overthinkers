"""Telegram client. Long polling, so it needs neither a public address nor a paid host."""

import asyncio
import logging
from collections import defaultdict
from typing import Any
from uuid import UUID

from apps.telegram.client import TelegramClient, TelegramError
from apps.telegram.texts import TEXTS
from backend.core.types import Locale
from backend.infrastructure.persistence.companions import claim_checkin
from backend.infrastructure.persistence.conversations import add_message, latest_conversation
from backend.infrastructure.persistence.models import Conversation, Profile
from backend.modules.ai import LimitReachedError, ProviderError
from backend.modules.companion import checkin_text
from backend.modules.conversation import NothingToAnswerError, ReplyText
from backend.modules.safety import RiskTier, assess, format_resources, resources_for
from backend.services import Services

logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 8000
CHECKIN_INTERVAL_SECONDS = 300
RETRY_SECONDS = 5


class TelegramBot:
    def __init__(self, services: Services, client: TelegramClient) -> None:
        self._services = services
        self._client = client

    async def run(self) -> None:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._poll())
            tasks.create_task(self._send_checkins_forever())

    async def _poll(self) -> None:
        offset = 0
        while True:
            try:
                updates = await self._client.updates(offset)
            except TelegramError:
                logger.warning("Telegram polling failed", exc_info=True)
                await asyncio.sleep(RETRY_SECONDS)
                continue
            # In order within a chat, in parallel across chats.
            chats: dict[object, list[dict[str, Any]]] = defaultdict(list)
            for update in updates:
                offset = max(offset, update["update_id"] + 1)
                chats[update.get("message", {}).get("chat", {}).get("id")].append(update)
            await asyncio.gather(*(self._handle_all(chat) for chat in chats.values()))

    async def _handle_all(self, updates: list[dict[str, Any]]) -> None:
        for update in updates:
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
        if command == "/start" and argument:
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
                session.add(Conversation(account_id=account_id))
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
                conversation = Conversation(account_id=account_id)
                session.add(conversation)
                await session.flush()
            await add_message(session, conversation, "user", text)
            conversation_id = conversation.id
        try:
            await self._client.show_typing(chat_id)
        except TelegramError:
            logger.info("Typing indicator failed")

        reply = ""
        try:
            async for part in self._services.conversations.reply(account_id, conversation_id):
                if isinstance(part, ReplyText):
                    reply += part.text
        except LimitReachedError:
            reply = texts["limit"]
        except ProviderError:
            reply = texts["failed"]
        except NothingToAnswerError:
            reply = reply or texts["failed"]
        # The crisis reply already lists help lines.
        if assess(text) is RiskTier.ELEVATED:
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
                if not await claim_checkin(session, account_id, now, for_telegram=True):
                    continue
                profile = await session.get_one(Profile, account_id)
                text = checkin_text(Locale(profile.locale), now)
            # Claimed before sending: missing one is better than sending it repeatedly.
            try:
                await self._client.send(telegram_user_id, text)
            except TelegramError:
                logger.warning("A check-in could not be delivered")
