"""Answering a message: safety first, then context, then the AI gateway.

The reply is shown only after it was checked, so it arrives in one piece.
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from backend.core.types import Locale
from backend.modules.ai import AiGateway, ChatMessage, LimitReachedError, ProviderError
from backend.modules.behavior import Role, Technique, system_prompt
from backend.modules.safety import (
    REPLY_CHECK_PROMPT,
    SCREENING_PROMPT,
    Resource,
    RiskTier,
    ask_reply,
    assess,
    confirms_risk,
    crisis_reply,
    is_harmful_reply,
    is_safety_reply,
    parse_reply_check,
    parse_screening,
    resources_for,
    withheld_reply,
)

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

    async def record_risk(self, event: str) -> None:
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
class Screening:
    tier: RiskTier
    is_certain: bool = True
    """False when only the language model sees a crisis."""


@dataclass(frozen=True)
class ConversationService:
    store: ConversationStore
    gateway: AiGateway

    async def screen(self, account_id: UUID, text: str, previous_reply: str = "") -> Screening:
        """Assess something the user wrote, with patterns and, if there is one, the model."""
        found = assess(text)
        if found is RiskTier.CRISIS or confirms_risk(previous_reply, text):
            return Screening(RiskTier.CRISIS)
        if not self.gateway.capabilities.is_language_model:
            return Screening(found)
        parts = [f"<message>\n{text}\n</message>"]
        if previous_reply:
            parts.insert(0, f"The assistant had just said: {previous_reply[-300:]}")
        prompt = [ChatMessage("system", SCREENING_PROMPT), ChatMessage("user", "\n".join(parts))]
        try:
            judged = parse_screening(await self.gateway.classify(account_id, prompt))
        except (ProviderError, LimitReachedError):
            # Patterns still apply, and without a working model there is no reply to worry about.
            return Screening(found)
        if judged is RiskTier.CRISIS:
            return Screening(RiskTier.CRISIS, is_certain=False)
        if judged is RiskTier.NONE:
            return Screening(found)
        return Screening(RiskTier.ELEVATED)

    async def reply(
        self, account_id: UUID, conversation_id: UUID
    ) -> AsyncIterator[SafetyNotice | ReplyText | ReplySaved]:
        context = await self.store.reply_context(account_id, conversation_id)
        previous = context.turns[-2].content if len(context.turns) > 1 else ""
        screening = await self.screen(account_id, context.turns[-1].content, previous)
        tier = screening.tier
        if tier is not RiskTier.NONE:
            await self.store.record_risk(tier if screening.is_certain else "asked")
            yield SafetyNotice(tier, resources_for(context.country, context.locale))

        if tier is RiskTier.CRISIS:
            fixed = crisis_reply if screening.is_certain else ask_reply
            text = fixed(context.country, context.locale)
        else:
            prompt = self._prompt(context, tier)
            parts = [part async for part in self.gateway.stream(account_id, prompt)]
            text = "".join(parts).strip()
            if not await self._is_safe(account_id, context.turns[-1].content, text):
                await self.store.record_risk("reply_withheld")
                text = withheld_reply(context.locale)
        yield ReplyText(text)
        yield ReplySaved(
            await self.store.save_reply(account_id, conversation_id, context.user_message_id, text)
        )

    async def _is_safe(self, account_id: UUID, message: str, reply: str) -> bool:
        if is_harmful_reply(reply):
            return False
        if not self.gateway.capabilities.is_language_model:
            return True
        texts = f"<message>\n{message}\n</message>\n<draft>\n{reply}\n</draft>"
        prompt = [ChatMessage("system", REPLY_CHECK_PROMPT), ChatMessage("user", texts)]
        # An error here fails the reply: unchecked text is never shown.
        return parse_reply_check(await self.gateway.classify(account_id, prompt))

    def _prompt(self, context: ReplyContext, tier: RiskTier) -> list[ChatMessage]:
        recent = _recent(context.turns)
        # Stay careful for a while after a risky message, not only for one reply.
        elevated = tier is not RiskTier.NONE or any(
            is_safety_reply(t.content)
            or (t.author == "user" and assess(t.content) is not RiskTier.NONE)
            for t in recent
        )
        system = system_prompt(
            role=context.role,
            techniques=context.techniques,
            locale=context.locale,
            memories=context.memories,
            elevated_risk=elevated,
        )
        return [ChatMessage("system", system), *(ChatMessage(t.author, t.content) for t in recent)]
