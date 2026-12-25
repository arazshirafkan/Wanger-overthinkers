from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.types import Locale
from backend.infrastructure.persistence.database import Database
from backend.infrastructure.persistence.memories import usable_memories
from backend.infrastructure.persistence.models import Conversation, Message, Profile, RiskCount
from backend.modules.behavior import Role, Technique
from backend.modules.conversation import NothingToAnswerError, ReplyContext, Turn
from backend.modules.safety import RiskTier

CONTEXT_MESSAGES = 40
TITLE_LENGTH = 60


async def find_conversation(
    session: AsyncSession, account_id: UUID, conversation_id: UUID, *, lock: bool = False
) -> Conversation | None:
    query = (
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .where(Conversation.account_id == account_id)
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def add_message(
    session: AsyncSession, conversation: Conversation, author: str, content: str
) -> Message:
    message = Message(
        conversation_id=conversation.id,
        account_id=conversation.account_id,
        author=author,
        content=content,
    )
    session.add(message)
    conversation.updated_at = datetime.now(UTC)
    if author == "user" and not conversation.title:
        title = " ".join(content.split())
        shortened = title[:TITLE_LENGTH].rstrip() + "…"
        conversation.title = title if len(title) <= TITLE_LENGTH else shortened
    await session.flush()
    return message


class DatabaseConversationStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def reply_context(self, account_id: UUID, conversation_id: UUID) -> ReplyContext:
        async with self._database.account(account_id) as session:
            conversation = await find_conversation(session, account_id, conversation_id)
            if conversation is None:
                raise NothingToAnswerError
            messages = list(
                await session.scalars(
                    select(Message)
                    .where(Message.conversation_id == conversation_id)
                    .where(Message.account_id == account_id)
                    .order_by(Message.position.desc())
                    .limit(CONTEXT_MESSAGES)
                )
            )[::-1]
            if not messages or messages[-1].author != "user":
                raise NothingToAnswerError
            profile = await session.get_one(Profile, account_id)
            return ReplyContext(
                user_message_id=messages[-1].id,
                turns=[
                    Turn("user" if m.author == "user" else "assistant", m.content) for m in messages
                ],
                role=Role(conversation.role),
                techniques=[Technique(t) for t in conversation.techniques],
                locale=Locale(profile.locale),
                country=profile.country,
                memories=await usable_memories(session, account_id, conversation_id),
            )

    async def save_reply(
        self, account_id: UUID, conversation_id: UUID, user_message_id: UUID, content: str
    ) -> UUID:
        async with self._database.account(account_id) as session:
            conversation = await find_conversation(session, account_id, conversation_id, lock=True)
            if conversation is None:
                raise NothingToAnswerError
            latest = await session.scalar(
                select(Message.id)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.position.desc())
                .limit(1)
            )
            if latest != user_message_id:
                raise NothingToAnswerError
            return (await add_message(session, conversation, "assistant", content)).id

    async def record_risk(self, tier: RiskTier) -> None:
        async with self._database.system() as session:
            await session.execute(
                insert(RiskCount)
                .values(day=datetime.now(UTC).date(), tier=tier, count=1)
                .on_conflict_do_update(
                    index_elements=["day", "tier"], set_={"count": RiskCount.count + 1}
                )
            )


async def latest_conversation(session: AsyncSession, account_id: UUID) -> Conversation | None:
    return await session.scalar(
        select(Conversation)
        .where(Conversation.account_id == account_id)
        .order_by(Conversation.updated_at.desc())
        .limit(1)
    )
