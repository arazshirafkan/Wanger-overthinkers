"""Answering a message: safety first, then context, then the AI gateway."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from backend.core.types import Locale
from backend.modules.ai import AiGateway, ChatMessage
from backend.modules.behavior import Role, Technique, system_prompt
from backend.modules.safety import Resource, RiskTier, assess, crisis_reply, resources_for

MAX_CONTEXT_CHARACTERS = 12_000


@dataclass(frozen=True)
class Turn:
    author: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class ReplyContext:
    """Everything needed to answer the latest user message."""

    user_message_id: UUID
    turns: Sequence[Turn]  # oldest first, ending with the user's message
    role: Role
    techniques: Sequence[Technique]
    locale: Locale
    country: str | None
    memories: Sequence[str]


@dataclass(frozen=True)
class SafetyNotice:
    tier: RiskTier
    resources: tuple[Resource, ...]


@dataclass(frozen=True)
class ReplyText:
    text: str


@dataclass(frozen=True)
class ReplySaved:
    message_id: UUID


class NothingToAnswerError(Exception):
    """The conversation does not exist, or its last message is already answered."""


class ConversationStore(Protocol):
    async def reply_context(self, account_id: UUID, conversation_id: UUID) -> ReplyContext: ...

    async def save_reply(
        self, account_id: UUID, conversation_id: UUID, user_message_id: UUID, content: str
    ) -> UUID:
        """Store the reply unless the message was answered or deleted in the meantime."""
        ...

    async def record_risk(self, tier: RiskTier) -> None:
        """Count the event for safety monitoring. Must not be linked to the account."""
        ...


def _recent(turns: Sequence[Turn]) -> list[Turn]:
    """The newest turns that fit; always at least the last one."""
    kept: list[Turn] = []
    size = 0
    for turn in reversed(turns):
        size += len(turn.content)
        if kept and size > MAX_CONTEXT_CHARACTERS:
            break
        kept.append(turn)
    return kept[::-1]


@dataclass(frozen=True)
class ConversationService:
    store: ConversationStore
    gateway: AiGateway

    async def reply(
        self, account_id: UUID, conversation_id: UUID
    ) -> AsyncIterator[SafetyNotice | ReplyText | ReplySaved]:
        context = await self.store.reply_context(account_id, conversation_id)
        tier = assess(context.turns[-1].content)
        if tier is not RiskTier.NONE:
            await self.store.record_risk(tier)
            yield SafetyNotice(tier, resources_for(context.country, context.locale))

        if tier is RiskTier.CRISIS:
            text = crisis_reply(context.country, context.locale)
            yield ReplyText(text)
        else:
            parts: list[str] = []
            async for delta in self.gateway.stream(account_id, self._prompt(context, tier)):
                parts.append(delta)
                yield ReplyText(delta)
            text = "".join(parts).strip()
        yield ReplySaved(
            await self.store.save_reply(account_id, conversation_id, context.user_message_id, text)
        )

    def _prompt(self, context: ReplyContext, tier: RiskTier) -> list[ChatMessage]:
        recent = _recent(context.turns)
        # Stay careful for a while after a risky message, not only for one reply.
        elevated = tier is not RiskTier.NONE or any(
            t.author == "user" and assess(t.content) is not RiskTier.NONE for t in recent
        )
        system = system_prompt(
            role=context.role,
            techniques=context.techniques,
            locale=context.locale,
            memories=context.memories,
            elevated_risk=elevated,
        )
        return [ChatMessage("system", system), *(ChatMessage(t.author, t.content) for t in recent)]
