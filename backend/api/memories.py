from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import AccountDep, LimiterDep, ServicesDep
from backend.core.types import Locale
from backend.infrastructure.persistence.conversations import find_conversation
from backend.infrastructure.persistence.memories import (
    current_consents,
    delete_memory,
    list_memories,
    record_consent,
    require_consent,
    texts_for_suggestions,
)
from backend.infrastructure.persistence.models import Memory, Message, Profile
from backend.modules.ai import LimitReachedError, ProviderError, Purpose
from backend.modules.memory import (
    MAX_MEMORY_LENGTH,
    Confidence,
    ConsentRequiredError,
    MemoryKind,
    MemoryStatus,
    SensitiveCategory,
    parse_suggestions,
    suggestion_messages,
)

router = APIRouter(tags=["memory"])

Content = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MEMORY_LENGTH)
]


class MemoryFields(BaseModel):
    content: Content
    # Required on purpose: the user decides, and "not sure" has to be treated as sensitive.
    sensitivity: Literal["normal", "sensitive"]
    sensitive_category: SensitiveCategory | None = None
    paused: bool = False
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _category_matches(self) -> Self:
        if (self.sensitivity == "sensitive") != (self.sensitive_category is not None):
            raise ValueError("A category is required for sensitive memories, and only for those")
        return self


class MemoryIn(MemoryFields):
    kind: Literal[MemoryKind.USER_STATEMENT, MemoryKind.HYPOTHESIS] = MemoryKind.USER_STATEMENT
    source_message_id: UUID | None = None
    source_conversation_id: UUID | None = None
    only_this_conversation: bool = False

    @model_validator(mode="after")
    def _scope_has_a_conversation(self) -> Self:
        if self.only_this_conversation and self.source_conversation_id is None:
            raise ValueError("only_this_conversation needs source_conversation_id")
        return self


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: MemoryKind
    content: str
    confidence: Confidence
    sensitive_category: SensitiveCategory | None
    source_conversation_id: UUID | None
    scope_conversation_id: UUID | None
    expires_at: datetime | None
    corrected_at: datetime | None
    created_at: datetime


class MemoryWithStatus(MemoryOut):
    status: MemoryStatus


class ConsentIn(BaseModel):
    granted: bool


class Suggestions(BaseModel):
    suggestions: list[str]


async def _consent(
    session: AsyncSession, account_id: UUID, category: SensitiveCategory | None
) -> UUID | None:
    try:
        return await require_consent(session, account_id, category)
    except ConsentRequiredError:
        raise HTTPException(409, "Consent is required for this category") from None


@router.get("/memories")
async def get_memories(account_id: AccountDep, services: ServicesDep) -> list[MemoryWithStatus]:
    async with services.database.account(account_id) as session:
        return [
            MemoryWithStatus(**MemoryOut.model_validate(memory).model_dump(), status=status)
            for memory, status in await list_memories(session, account_id)
        ]


@router.post("/memories", status_code=201)
async def create_memory(
    body: MemoryIn, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> MemoryOut:
    limiter.check(f"memories:{account_id}", limit=60, seconds=3600)
    async with services.database.account(account_id) as session:
        if body.source_conversation_id and not await find_conversation(
            session, account_id, body.source_conversation_id
        ):
            raise HTTPException(404, "Conversation not found")
        if body.source_message_id and not await session.scalar(
            select(Message.id)
            .where(Message.id == body.source_message_id)
            .where(Message.conversation_id == body.source_conversation_id)
            .where(Message.account_id == account_id)
        ):
            raise HTTPException(404, "Message not found")
        is_guess = body.kind is MemoryKind.HYPOTHESIS
        memory = Memory(
            account_id=account_id,
            kind=body.kind,
            content=body.content,
            confidence=Confidence.LOW if is_guess else Confidence.HIGH,
            sensitive_category=body.sensitive_category,
            consent_id=await _consent(session, account_id, body.sensitive_category),
            source_message_id=body.source_message_id,
            source_conversation_id=body.source_conversation_id,
            scope_conversation_id=(
                body.source_conversation_id if body.only_this_conversation else None
            ),
            paused=body.paused,
            expires_at=body.expires_at,
        )
        session.add(memory)
        await session.flush()
        await session.refresh(memory)
        return MemoryOut.model_validate(memory)


@router.put("/memories/{memory_id}")
async def correct_memory(
    memory_id: UUID, body: MemoryFields, account_id: AccountDep, services: ServicesDep
) -> MemoryOut:
    """Correct a memory or change how it is used. Changing the text makes it the user's own."""
    async with services.database.account(account_id) as session:
        memory = await session.scalar(
            select(Memory)
            .where(Memory.id == memory_id)
            .where(Memory.account_id == account_id)
            .with_for_update()
        )
        if memory is None:
            raise HTTPException(404, "Not found")
        if memory.content != body.content:
            memory.content = body.content
            memory.kind = MemoryKind.USER_STATEMENT
            memory.confidence = Confidence.HIGH
            memory.corrected_at = datetime.now(UTC)
        # Saving re-confirms a sensitive memory under the consent that is valid now.
        memory.consent_id = await _consent(session, account_id, body.sensitive_category)
        memory.sensitive_category = body.sensitive_category
        memory.paused = body.paused
        memory.expires_at = body.expires_at
        return MemoryOut.model_validate(memory)


@router.post("/memories/{memory_id}/confirm")
async def confirm_memory(
    memory_id: UUID, account_id: AccountDep, services: ServicesDep
) -> MemoryOut:
    """The user says a guess is right. Only this turns a hypothesis into a statement."""
    async with services.database.account(account_id) as session:
        memory = await session.scalar(
            select(Memory).where(Memory.id == memory_id).where(Memory.account_id == account_id)
        )
        if memory is None:
            raise HTTPException(404, "Not found")
        memory.kind = MemoryKind.USER_STATEMENT
        memory.confidence = Confidence.HIGH
        return MemoryOut.model_validate(memory)


@router.delete("/memories/{memory_id}", status_code=204)
async def remove_memory(memory_id: UUID, account_id: AccountDep, services: ServicesDep) -> None:
    async with services.database.account(account_id) as session:
        if not await delete_memory(session, account_id, memory_id):
            raise HTTPException(404, "Not found")


@router.get("/consents")
async def get_consents(
    account_id: AccountDep, services: ServicesDep
) -> dict[SensitiveCategory, bool]:
    async with services.database.account(account_id) as session:
        granted = await current_consents(session, account_id)
    return {category: category in granted for category in SensitiveCategory}


@router.put("/consents/{category}", status_code=204)
async def set_consent(
    category: SensitiveCategory, body: ConsentIn, account_id: AccountDep, services: ServicesDep
) -> None:
    async with services.database.account(account_id) as session:
        if (category in await current_consents(session, account_id)) != body.granted:
            await record_consent(session, account_id, category, body.granted)


@router.post("/conversations/{conversation_id}/memory-suggestions")
async def suggest_memories(
    conversation_id: UUID, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> Suggestions:
    """Ask the AI what may be worth remembering. Nothing is stored until the user accepts."""
    limiter.check(f"suggestions:{account_id}", limit=5, seconds=60)
    if not services.gateway.capabilities.is_language_model:
        raise HTTPException(409, "Suggestions need a language model")
    async with services.database.account(account_id) as session:
        if not await find_conversation(session, account_id, conversation_id):
            raise HTTPException(404, "Not found")
        locale = Locale((await session.get_one(Profile, account_id)).locale)
        texts = await texts_for_suggestions(session, account_id, conversation_id)
    if not texts:
        return Suggestions(suggestions=[])
    try:
        parts = [
            part
            async for part in services.gateway.stream(
                account_id, suggestion_messages(texts, locale), Purpose.SUGGESTION
            )
        ]
    except LimitReachedError:
        raise HTTPException(429, "Usage limit reached") from None
    except ProviderError:
        raise HTTPException(502, "The AI provider failed") from None
    return Suggestions(suggestions=parse_suggestions("".join(parts)))
