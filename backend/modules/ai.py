"""Internal AI gateway (ADR 0002). Product code depends on this, never on a provider."""

import asyncio
import math
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Capabilities:
    provider: str
    model: str
    is_language_model: bool
    """False for the scripted demo, which cannot follow open-ended instructions."""


@dataclass(frozen=True)
class Pricing:
    """USD per million tokens, which equals micro-USD per token."""

    input: float = 0
    output: float = 0

    def cost_micro_usd(self, usage: Usage) -> int:
        return math.ceil(usage.input_tokens * self.input + usage.output_tokens * self.output)


class Purpose(StrEnum):
    REPLY = "reply"
    SCREENING = "screening"
    SUGGESTION = "suggestion"


class ProviderError(Exception):
    """The provider failed. Never carries request or response content."""


class LimitReachedError(Exception):
    """A usage or spending limit stopped the call before it was made."""


class AiProvider(Protocol):
    capabilities: Capabilities

    def stream(
        self, messages: Sequence[ChatMessage], max_output_tokens: int, temperature: float
    ) -> AsyncIterator[TextDelta | Usage]:
        """Yield text, and usage once if the provider reports it."""
        ...


class UsageLedger(Protocol):
    async def reserve(
        self,
        account_id: UUID,
        purpose: Purpose,
        capabilities: Capabilities,
        worst_case: Usage,
        cost: int,
    ) -> UUID:
        """Atomically check every limit and record the worst case, or raise LimitReachedError.

        The daily limit applies to replies and suggestions; screening must not use it up.
        """
        ...

    async def settle(self, reservation_id: UUID, usage: Usage, cost: int) -> None: ...


# Low on purpose. At the usual default of 1, a small model answered rudely in Persian and
# confirmed a user's assumption as fact.
REPLY_TEMPERATURE = 0.3


def estimate_tokens(text: str) -> int:
    # One token per UTF-8 byte is an upper bound for byte-level tokenizers. Limits need a
    # bound rather than an average, and Persian uses far more tokens per character.
    return len(text.encode())


@dataclass
class AiGateway:
    provider: AiProvider
    ledger: UsageLedger
    pricing: Pricing = field(default_factory=Pricing)
    max_output_tokens: int = 800
    timeout_seconds: float = 120
    first_token_attempts: int = 2

    @property
    def capabilities(self) -> Capabilities:
        return self.provider.capabilities

    async def stream(
        self,
        account_id: UUID,
        messages: Sequence[ChatMessage],
        purpose: Purpose = Purpose.REPLY,
        max_output_tokens: int | None = None,
        temperature: float = REPLY_TEMPERATURE,
    ) -> AsyncIterator[str]:
        max_output = max_output_tokens or self.max_output_tokens
        input_bound = sum(estimate_tokens(m.content) + 16 for m in messages)
        # Every attempt may be billed, so reserve for all of them.
        worst_case = Usage(
            input_bound * self.first_token_attempts,
            max_output * self.first_token_attempts,
        )
        reservation = await self.ledger.reserve(
            account_id,
            purpose,
            self.capabilities,
            worst_case,
            self.pricing.cost_micro_usd(worst_case),
        )
        # Until settled, the worst case stays on the books. That is deliberate: after a
        # timeout or a disconnect, we do not know what the provider will bill.
        for attempt in range(1, self.first_token_attempts + 1):
            started = False
            usage: Usage | None = None
            output_tokens = 0
            try:
                async with asyncio.timeout(self.timeout_seconds):
                    async for event in self.provider.stream(messages, max_output, temperature):
                        if isinstance(event, Usage):
                            usage = event
                            continue
                        started = True
                        output_tokens += estimate_tokens(event.text)
                        yield event.text
            except (ProviderError, TimeoutError) as error:
                if started or attempt == self.first_token_attempts:
                    raise ProviderError("The AI provider did not complete the reply") from error
                continue
            if not started:
                if attempt == self.first_token_attempts:
                    raise ProviderError("The AI provider returned an empty reply")
                continue
            if attempt == 1:
                usage = usage or Usage(input_bound, output_tokens)
                await self.ledger.settle(reservation, usage, self.pricing.cost_micro_usd(usage))
            return

    async def classify(self, account_id: UUID, messages: Sequence[ChatMessage]) -> str:
        """A one-word answer, for safety decisions."""
        parts = self.stream(
            account_id, messages, Purpose.SCREENING, max_output_tokens=8, temperature=0
        )
        return "".join([part async for part in parts])
