import json
from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints
from sqlalchemy import delete, select

from backend.api.dependencies import AccountDep, LimiterDep, ServicesDep
from backend.infrastructure.persistence.conversations import (
    add_message,
    find_conversation,
    new_conversation,
)
from backend.infrastructure.persistence.models import Conversation, Message
from backend.modules.ai import LimitReachedError, ProviderError
from backend.modules.behavior import Role, Technique
from backend.modules.conversation import (
    ConversationService,
    NothingToAnswerError,
    ReplyText,
    SafetyNotice,
)
from backend.services import Services

router = APIRouter(prefix="/conversations", tags=["conversations"])

Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class ConversationIn(BaseModel):
    """Whatever is left out comes from the user's defaults, or stays as it is."""

    role: Role | None = None
    techniques: list[Technique] | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: Annotated[str, BeforeValidator(lambda title: title or "")]
    role: Role
    techniques: list[Technique]
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author: Literal["user", "assistant"]
    content: str
    rating: Literal[-1, 1] | None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class MessageIn(BaseModel):
    content: Content


class RatingIn(BaseModel):
    rating: Literal[-1, 1] | None


def _not_found() -> HTTPException:
    return HTTPException(404, "Not found")


@router.get("")
async def list_conversations(
    account_id: AccountDep, services: ServicesDep
) -> list[ConversationOut]:
    async with services.database.account(account_id) as session:
        rows = await session.scalars(
            select(Conversation)
            .where(Conversation.account_id == account_id)
            .order_by(Conversation.updated_at.desc())
        )
        return [ConversationOut.model_validate(row) for row in rows]


@router.post("", status_code=201)
async def create_conversation(
    body: ConversationIn, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> ConversationOut:
    limiter.check(f"conversations:{account_id}", limit=60, seconds=3600)
    async with services.database.account(account_id) as session:
        techniques = None if body.techniques is None else unique(body.techniques)
        conversation = await new_conversation(session, account_id, body.role, techniques)
        return ConversationOut.model_validate(conversation)


def unique(techniques: Sequence[Technique]) -> list[str]:
    return [t.value for t in dict.fromkeys(techniques)]


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: UUID, account_id: AccountDep, services: ServicesDep
) -> ConversationDetail:
    async with services.database.account(account_id) as session:
        conversation = await find_conversation(session, account_id, conversation_id)
        if conversation is None:
            raise _not_found()
        messages = await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .where(Message.account_id == account_id)
            .order_by(Message.position)
        )
        return ConversationDetail(
            **ConversationOut.model_validate(conversation).model_dump(),
            messages=[MessageOut.model_validate(m) for m in messages],
        )


@router.put("/{conversation_id}")
async def update_conversation(
    conversation_id: UUID, body: ConversationIn, account_id: AccountDep, services: ServicesDep
) -> ConversationOut:
    async with services.database.account(account_id) as session:
        conversation = await find_conversation(session, account_id, conversation_id, lock=True)
        if conversation is None:
            raise _not_found()
        if body.role is not None:
            conversation.role = body.role
        if body.techniques is not None:
            conversation.techniques = unique(body.techniques)
        return ConversationOut.model_validate(conversation)


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID, account_id: AccountDep, services: ServicesDep
) -> None:
    async with services.database.account(account_id) as session:
        deleted = await session.scalar(
            delete(Conversation)
            .where(Conversation.id == conversation_id)
            .where(Conversation.account_id == account_id)
            .returning(Conversation.id)
        )
    if deleted is None:
        raise _not_found()


@router.post("/{conversation_id}/messages", response_class=StreamingResponse)
async def send_message(
    conversation_id: UUID,
    body: MessageIn,
    account_id: AccountDep,
    services: ServicesDep,
    limiter: LimiterDep,
) -> StreamingResponse:
    """Store the message, then stream the reply as server-sent events.

    Events: accepted {id}, safety {tier, resources}, delta {text}, saved {id}, error {code}.
    The reply is checked before it is sent, so today it arrives as one delta.
    """
    limiter.check(f"messages:{account_id}", limit=20, seconds=60)
    async with services.database.account(account_id) as session:
        conversation = await find_conversation(session, account_id, conversation_id, lock=True)
        if conversation is None:
            raise _not_found()
        message = await add_message(session, conversation, "user", body.content)
    # Committed before the AI is called: a failing provider never loses the user's words.
    return _stream(services, account_id, conversation_id, accepted=message.id)


@router.post("/{conversation_id}/reply", response_class=StreamingResponse)
async def retry_reply(
    conversation_id: UUID, account_id: AccountDep, services: ServicesDep, limiter: LimiterDep
) -> StreamingResponse:
    """Answer the last message again after an error. Same events as sending."""
    limiter.check(f"messages:{account_id}", limit=20, seconds=60)
    async with services.database.account(account_id) as session:
        if await find_conversation(session, account_id, conversation_id) is None:
            raise _not_found()
    return _stream(services, account_id, conversation_id)


@router.delete("/{conversation_id}/messages/{message_id}", status_code=204)
async def delete_message(
    conversation_id: UUID, message_id: UUID, account_id: AccountDep, services: ServicesDep
) -> None:
    async with services.database.account(account_id) as session:
        deleted = await session.scalar(
            delete(Message)
            .where(Message.id == message_id)
            .where(Message.conversation_id == conversation_id)
            .where(Message.account_id == account_id)
            .returning(Message.id)
        )
    if deleted is None:
        raise _not_found()


@router.put("/{conversation_id}/messages/{message_id}/rating", status_code=204)
async def rate_message(
    conversation_id: UUID,
    message_id: UUID,
    body: RatingIn,
    account_id: AccountDep,
    services: ServicesDep,
) -> None:
    async with services.database.account(account_id) as session:
        message = await session.scalar(
            select(Message)
            .where(Message.id == message_id)
            .where(Message.conversation_id == conversation_id)
            .where(Message.account_id == account_id)
            .where(Message.author == "assistant")
        )
        if message is None:
            raise _not_found()
        message.rating = body.rating


def _stream(
    services: Services, account_id: UUID, conversation_id: UUID, accepted: UUID | None = None
) -> StreamingResponse:
    return StreamingResponse(
        _events(services.conversations, account_id, conversation_id, accepted),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no"},
    )


def _event(name: str, **data: object) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _events(
    service: ConversationService, account_id: UUID, conversation_id: UUID, accepted: UUID | None
) -> AsyncIterator[str]:
    if accepted:
        yield _event("accepted", id=str(accepted))
    try:
        async for part in service.reply(account_id, conversation_id):
            if isinstance(part, SafetyNotice):
                resources = [{"name": r.name, "contact": r.contact} for r in part.resources]
                yield _event("safety", tier=part.tier, resources=resources)
            elif isinstance(part, ReplyText):
                yield _event("delta", text=part.text)
            else:
                yield _event("saved", id=str(part.message_id))
    except LimitReachedError:
        yield _event("error", code="limit_reached")
    except ProviderError:
        yield _event("error", code="provider_failed")
    except NothingToAnswerError:
        yield _event("error", code="nothing_to_answer")
