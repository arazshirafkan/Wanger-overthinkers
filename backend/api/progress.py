import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import ColumnElement, delete, func, select

from backend.api.account import ResourceOut
from backend.api.dependencies import AccountDep, LimiterDep, ServicesDep
from backend.core.types import Locale
from backend.infrastructure.persistence.models import (
    Conversation,
    Exercise,
    Goal,
    Memory,
    Message,
    Profile,
)
from backend.modules.progress import QUESTIONS, ExerciseKind, GoalStatus, tension_change
from backend.modules.safety import RiskTier, resources_for
from backend.services import Services

router = APIRouter(tags=["progress"])

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Step = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Answer = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Tension = Annotated[int, Field(ge=0, le=10)]


class GoalIn(BaseModel):
    title: Title
    next_step: Step = ""
    status: GoalStatus = GoalStatus.OPEN
    share_with_assistant: bool = False


class GoalOut(GoalIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    finished_at: datetime | None


class ExerciseIn(BaseModel):
    kind: ExerciseKind
    answers: dict[str, Answer]
    tension_before: Tension | None = None
    tension_after: Tension | None = None

    @model_validator(mode="after")
    def _answers_fit(self) -> Self:
        if not set(self.answers) <= set(QUESTIONS[self.kind]) or not any(self.answers.values()):
            raise ValueError("Answer at least one question of this exercise")
        return self


class ExerciseOut(ExerciseIn):
    id: UUID
    created_at: datetime


class Saved(BaseModel):
    id: UUID
    # Not empty when the text suggests that the user may need help from people.
    resources: list[ResourceOut]


class TensionOut(BaseModel):
    exercises: int
    average_before: float
    average_after: float


class Report(BaseModel):
    days: int
    conversations: int
    messages: int
    goals_open: int
    goals_done: int
    exercises: int
    memories: int
    tension: TensionOut | None


async def _help_for(services: Services, account_id: UUID, text: str) -> list[ResourceOut]:
    """People write about risk in forms too, not only in the chat."""
    screening = await services.conversations.screen(account_id, text)
    if screening.tier is RiskTier.NONE:
        return []
    await services.conversations.store.record_risk(screening.tier)
    async with services.database.account(account_id) as session:
        profile = await session.get_one(Profile, account_id)
        found = resources_for(profile.country, Locale(profile.locale))
    return [ResourceOut(name=r.name, contact=r.contact) for r in found]


@router.get("/goals")
async def list_goals(account_id: AccountDep, services: ServicesDep) -> list[GoalOut]:
    async with services.database.account(account_id) as session:
        goals = await session.scalars(
            select(Goal).where(Goal.account_id == account_id).order_by(Goal.created_at.desc())
        )
        return [GoalOut.model_validate(goal) for goal in goals]


@router.post("/goals", status_code=201)
async def create_goal(
    body: GoalIn, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> Saved:
    limiter.check(f"goals:{account_id}", limit=60, seconds=3600)
    async with services.database.account(account_id) as session:
        goal = Goal(account_id=account_id, **body.model_dump())
        session.add(goal)
        await session.flush()
        goal_id = goal.id
    help_lines = await _help_for(services, account_id, f"{body.title}\n{body.next_step}")
    return Saved(id=goal_id, resources=help_lines)


@router.put("/goals/{goal_id}")
async def update_goal(
    goal_id: UUID, body: GoalIn, account_id: AccountDep, services: ServicesDep
) -> GoalOut:
    async with services.database.account(account_id) as session:
        goal = await session.scalar(
            select(Goal)
            .where(Goal.id == goal_id)
            .where(Goal.account_id == account_id)
            .with_for_update()
        )
        if goal is None:
            raise HTTPException(404, "Not found")
        if goal.status != body.status:
            goal.finished_at = None if body.status is GoalStatus.OPEN else datetime.now(UTC)
        for name, value in body.model_dump().items():
            setattr(goal, name, value)
        return GoalOut.model_validate(goal)


@router.delete("/goals/{goal_id}", status_code=204)
async def delete_goal(goal_id: UUID, account_id: AccountDep, services: ServicesDep) -> None:
    async with services.database.account(account_id) as session:
        deleted = await session.scalar(
            delete(Goal)
            .where(Goal.id == goal_id)
            .where(Goal.account_id == account_id)
            .returning(Goal.id)
        )
    if deleted is None:
        raise HTTPException(404, "Not found")


@router.get("/exercises")
async def list_exercises(account_id: AccountDep, services: ServicesDep) -> list[ExerciseOut]:
    async with services.database.account(account_id) as session:
        rows = await session.scalars(
            select(Exercise)
            .where(Exercise.account_id == account_id)
            .order_by(Exercise.created_at.desc())
        )
        return [
            ExerciseOut(
                id=row.id,
                kind=ExerciseKind(row.kind),
                answers=json.loads(row.answers),
                tension_before=row.tension_before,
                tension_after=row.tension_after,
                created_at=row.created_at,
            )
            for row in rows
        ]


@router.post("/exercises", status_code=201)
async def create_exercise(
    body: ExerciseIn, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> Saved:
    limiter.check(f"exercises:{account_id}", limit=30, seconds=3600)
    async with services.database.account(account_id) as session:
        exercise = Exercise(
            account_id=account_id,
            kind=body.kind,
            answers=json.dumps(body.answers, ensure_ascii=False),
            tension_before=body.tension_before,
            tension_after=body.tension_after,
        )
        session.add(exercise)
        await session.flush()
        exercise_id = exercise.id
    help_lines = await _help_for(services, account_id, "\n".join(body.answers.values()))
    return Saved(id=exercise_id, resources=help_lines)


@router.delete("/exercises/{exercise_id}", status_code=204)
async def delete_exercise(exercise_id: UUID, account_id: AccountDep, services: ServicesDep) -> None:
    async with services.database.account(account_id) as session:
        deleted = await session.scalar(
            delete(Exercise)
            .where(Exercise.id == exercise_id)
            .where(Exercise.account_id == account_id)
            .returning(Exercise.id)
        )
    if deleted is None:
        raise HTTPException(404, "Not found")


@router.get("/report")
async def report(
    account_id: AccountDep,
    services: ServicesDep,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> Report:
    """Counts of the user's own activity, for the user only."""
    since = datetime.now(UTC) - timedelta(days=days)
    async with services.database.account(account_id) as session:

        async def count(model: type, *conditions: ColumnElement[bool]) -> int:
            query = (
                select(func.count())
                .select_from(model)
                .where(model.account_id == account_id, *conditions)  # type: ignore[attr-defined]
            )
            return await session.scalar(query) or 0

        tension = await session.execute(
            select(Exercise.tension_before, Exercise.tension_after)
            .where(Exercise.account_id == account_id)
            .where(Exercise.created_at >= since)
        )
        change = tension_change([(before, after) for before, after in tension])
        return Report(
            days=days,
            conversations=await count(Conversation, Conversation.created_at >= since),
            messages=await count(Message, Message.author == "user", Message.created_at >= since),
            goals_open=await count(Goal, Goal.status == GoalStatus.OPEN),
            goals_done=await count(Goal, Goal.status == GoalStatus.DONE, Goal.finished_at >= since),
            exercises=await count(Exercise, Exercise.created_at >= since),
            memories=await count(Memory),
            tension=TensionOut(**asdict(change)) if change else None,
        )
