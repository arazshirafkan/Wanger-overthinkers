from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.infrastructure.persistence.models import Companion
from backend.modules.companion import CompanionSettings, is_due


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


async def claim_checkin(
    session: AsyncSession, account_id: UUID, now: datetime, *, for_telegram: bool = False
) -> bool:
    """True if a check-in is due. Marks it as done in the same transaction, so it runs once."""
    row = await session.get(Companion, account_id, with_for_update=True)
    if row is None or (for_telegram and not row.telegram):
        return False
    if not is_due(to_settings(row), row.last_checkin_at, now):
        return False
    row.last_checkin_at = now
    return True
