"""Memory and consent storage. Deciding what the AI may see happens here, in one query."""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from backend.infrastructure.persistence.models import Consent, Memory, Message, Profile
from backend.modules.memory import ConsentRequiredError, MemoryStatus, SensitiveCategory, status_of

CONSENT_WORDING_VERSION = "2026-12-25"
MAX_MEMORIES_IN_CONTEXT = 20


def _consent_is_valid() -> ColumnElement[bool]:
    """Not sensitive, or the consent it was stored under was not withdrawn since.

    Granting consent again does not revive older memories; the user re-confirms each one.
    """
    withdrawal = aliased(Consent)
    given = aliased(Consent)
    withdrawn = exists().where(
        given.id == Memory.consent_id,
        withdrawal.account_id == given.account_id,
        withdrawal.category == given.category,
        withdrawal.granted.is_(False),
        withdrawal.position > given.position,
    )
    return or_(Memory.consent_id.is_(None), ~withdrawn)


async def usable_memories(
    session: AsyncSession, account_id: UUID, conversation_id: UUID
) -> Sequence[str]:
    kind_note = {"hypothesis": "(unconfirmed guess) ", "observation": "(observation) "}
    rows = await session.execute(
        select(Memory.kind, Memory.content)
        .where(Memory.account_id == account_id)
        .where(Memory.paused.is_(False))
        .where(or_(Memory.expires_at.is_(None), Memory.expires_at > func.now()))
        .where(
            or_(
                Memory.scope_conversation_id.is_(None),
                Memory.scope_conversation_id == conversation_id,
            )
        )
        .where(_consent_is_valid())
        .order_by(Memory.created_at.desc())
        .limit(MAX_MEMORIES_IN_CONTEXT)
    )
    return [kind_note.get(kind, "") + content for kind, content in rows]


async def list_memories(
    session: AsyncSession, account_id: UUID
) -> list[tuple[Memory, MemoryStatus]]:
    now = datetime.now(UTC)
    rows = await session.execute(
        select(Memory, _consent_is_valid())
        .where(Memory.account_id == account_id)
        .order_by(Memory.created_at.desc())
    )
    return [
        (
            memory,
            status_of(
                paused=memory.paused,
                expires_at=memory.expires_at,
                consent_is_valid=valid,
                now=now,
            ),
        )
        for memory, valid in rows
    ]


async def current_consents(session: AsyncSession, account_id: UUID) -> dict[str, Consent]:
    """The granted categories."""
    latest = await session.scalars(
        select(Consent)
        .where(Consent.account_id == account_id)
        .ext(distinct_on(Consent.category))
        .order_by(Consent.category, Consent.position.desc())
    )
    return {consent.category: consent for consent in latest if consent.granted}


async def record_consent(
    session: AsyncSession, account_id: UUID, category: SensitiveCategory, granted: bool
) -> None:
    session.add(
        Consent(
            account_id=account_id,
            category=category,
            granted=granted,
            wording_version=CONSENT_WORDING_VERSION,
        )
    )


async def require_consent(
    session: AsyncSession, account_id: UUID, category: SensitiveCategory | None
) -> UUID | None:
    if category is None:
        return None
    consent = (await current_consents(session, account_id)).get(category)
    if consent is None:
        raise ConsentRequiredError(category)
    return consent.id


async def delete_memory(session: AsyncSession, account_id: UUID, memory_id: UUID) -> bool:
    deleted = await session.scalar(
        delete(Memory)
        .where(Memory.account_id == account_id)
        .where(Memory.id == memory_id)
        .returning(Memory.id)
    )
    if deleted:
        await session.execute(
            update(Profile)
            .where(Profile.account_id == account_id)
            .values(memory_cutoff_at=func.now())
        )
    return deleted is not None


async def texts_for_suggestions(
    session: AsyncSession, account_id: UUID, conversation_id: UUID, limit: int = 30
) -> list[str]:
    """Recent user messages written after the last memory deletion."""
    cutoff = await session.scalar(
        select(Profile.memory_cutoff_at).where(Profile.account_id == account_id)
    )
    query = (
        select(Message.content)
        .where(Message.account_id == account_id)
        .where(Message.conversation_id == conversation_id)
        .where(Message.author == "user")
        .order_by(Message.position.desc())
        .limit(limit)
    )
    if cutoff:
        query = query.where(Message.created_at > cutoff)
    return list(await session.scalars(query))[::-1]
