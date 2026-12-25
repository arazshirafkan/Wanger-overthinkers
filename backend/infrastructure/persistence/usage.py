from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text, update

from backend.infrastructure.persistence.database import Database
from backend.infrastructure.persistence.models import AiUsage
from backend.modules.ai import Capabilities, LimitReachedError, Purpose, Usage


class DatabaseUsageLedger:
    def __init__(
        self, database: Database, *, monthly_budget_usd: float, daily_replies_per_account: int
    ) -> None:
        self._database = database
        self._budget = int(monthly_budget_usd * 1_000_000)
        self._daily_replies = daily_replies_per_account

    async def reserve(
        self,
        account_id: UUID,
        purpose: Purpose,
        capabilities: Capabilities,
        worst_case: Usage,
        cost: int,
    ) -> UUID:
        now = datetime.now(UTC)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        async with self._database.system() as session:
            # One reservation at a time, so parallel requests cannot overspend together.
            await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('ai_usage'))"))
            replies = await session.scalar(
                select(func.count())
                .select_from(AiUsage)
                .where(AiUsage.account_id == account_id)
                .where(AiUsage.purpose != Purpose.SCREENING)
                .where(AiUsage.created_at > now - timedelta(days=1))
            )
            if purpose is not Purpose.SCREENING and (replies or 0) >= self._daily_replies:
                raise LimitReachedError("daily replies")
            spent = await session.scalar(
                select(func.coalesce(func.sum(AiUsage.cost_micro_usd), 0)).where(
                    AiUsage.created_at >= month_start
                )
            )
            if int(spent or 0) + cost > self._budget:
                raise LimitReachedError("monthly budget")
            usage = AiUsage(
                account_id=account_id,
                purpose=purpose,
                provider=capabilities.provider,
                model=capabilities.model,
                input_tokens=worst_case.input_tokens,
                output_tokens=worst_case.output_tokens,
                cost_micro_usd=cost,
            )
            session.add(usage)
            await session.flush()
            return usage.id

    async def settle(self, reservation_id: UUID, usage: Usage, cost: int) -> None:
        async with self._database.system() as session:
            await session.execute(
                update(AiUsage)
                .where(AiUsage.id == reservation_id)
                .values(
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cost_micro_usd=cost,
                    settled=True,
                )
            )
