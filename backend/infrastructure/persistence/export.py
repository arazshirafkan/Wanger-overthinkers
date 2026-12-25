import json
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.infrastructure.persistence.memories import list_memories
from backend.infrastructure.persistence.models import (
    Account,
    AccountIdentity,
    AiUsage,
    Base,
    Companion,
    Consent,
    Conversation,
    Exercise,
    Goal,
    Message,
    Profile,
)

_INTERNAL = {"account_id", "position"}


def _row(entity: Base) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for column in inspect(type(entity)).columns:
        if column.key in _INTERNAL:
            continue
        value = getattr(entity, column.key)
        is_plain = value is None or isinstance(value, (str, int, bool, list))
        values[column.key] = value if is_plain else str(value)
    return values


async def export_account(session: AsyncSession, account_id: UUID) -> dict[str, Any]:
    """Everything stored about the account, except password, session and code hashes."""

    async def rows(model: Any, order: Any) -> Sequence[Any]:
        query = select(model).where(model.account_id == account_id).order_by(order)
        return (await session.scalars(query)).all()

    messages = await rows(Message, Message.position)
    return {
        "account": _row(await session.get_one(Account, account_id)),
        "sign_in_methods": [
            _row(i) for i in await rows(AccountIdentity, AccountIdentity.created_at)
        ],
        "profile": _row(await session.get_one(Profile, account_id)),
        "companion": [_row(c) for c in await rows(Companion, Companion.account_id)],
        "consents": [_row(c) for c in await rows(Consent, Consent.position)],
        "memories": [
            {**_row(memory), "status": status}
            for memory, status in await list_memories(session, account_id)
        ],
        "goals": [_row(g) for g in await rows(Goal, Goal.created_at)],
        "exercises": [
            {**_row(e), "answers": json.loads(e.answers)}
            for e in await rows(Exercise, Exercise.created_at)
        ],
        "conversations": [
            {
                **_row(conversation),
                "messages": [_row(m) for m in messages if m.conversation_id == conversation.id],
            }
            for conversation in await rows(Conversation, Conversation.created_at)
        ],
        "ai_usage": [_row(u) for u in await rows(AiUsage, AiUsage.created_at)],
    }


def to_markdown(data: dict[str, Any]) -> str:
    """The parts people want to read. The JSON export is the complete one."""
    lines = ["# Wanger Overthinkers", "", "## Memories", ""]
    lines += [f"- {m['content']} ({m['kind']}, {m['status']})" for m in data["memories"]] or ["-"]
    lines += ["", "## Goals", ""]
    lines += [f"- {g['title']} ({g['status']}) {g['next_step']}" for g in data["goals"]] or ["-"]
    for exercise in data["exercises"]:
        lines += ["", f"## Exercise: {exercise['kind']} · {exercise['created_at'][:16]}", ""]
        lines += [f"- {question}: {answer}" for question, answer in exercise["answers"].items()]
    for conversation in data["conversations"]:
        lines += ["", f"## {conversation['title'] or '-'}", ""]
        for message in conversation["messages"]:
            time = message["created_at"][:16]
            lines += [f"**{message['author']}** · {time}", "", message["content"], ""]
    return "\n".join(lines) + "\n"
