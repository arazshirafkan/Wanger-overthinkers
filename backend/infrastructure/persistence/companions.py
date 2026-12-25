from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.types import Locale
from backend.infrastructure.persistence.conversations import add_message, new_conversation
from backend.infrastructure.persistence.models import Companion, Conversation, Profile
from backend.modules.companion import CompanionSettings, checkin_text, is_due


def to_settings(row: Companion | None) -> CompanionSettings:
    if row is None:
        return CompanionSettings()
    return CompanionSettings(
        enabled=row.enabled,
        telegram=row.telegram,
        every_days=row.every_days,
        from_hour=row.from_hour,
        to_hour=row.to_hour,
        timezone=row.timezone,
    )


async def start_checkin(
    session: AsyncSession, account_id: UUID, now: datetime, *, for_telegram: bool = False
) -> tuple[Conversation, str] | None:
    """Open a conversation with today's question, if one is due.

    Marked as done in the same transaction, so it happens once. A question nobody answered is
    replaced, so ignored check-ins do not pile up.
    """
    row = await session.get(Companion, account_id, with_for_update=True)
    if row is None or (for_telegram and not row.telegram):
        return None
    if not is_due(to_settings(row), row.last_checkin_at, now):
        return None
    row.last_checkin_at = now
    await session.execute(
        delete(Conversation)
        .where(Conversation.account_id == account_id)
        .where(Conversation.is_open_checkin)
    )
    profile = await session.get_one(Profile, account_id)
    text = checkin_text(Locale(profile.locale), now)
    conversation = await new_conversation(session, account_id)
    conversation.is_open_checkin = True
    await add_message(session, conversation, "assistant", text)
    return conversation, text


async def open_checkin(session: AsyncSession, account_id: UUID) -> UUID | None:
    """The question that still waits for an answer, e.g. after reloading the page."""
    return await session.scalar(
        select(Conversation.id)
        .where(Conversation.account_id == account_id)
        .where(Conversation.is_open_checkin)
        .limit(1)
    )
