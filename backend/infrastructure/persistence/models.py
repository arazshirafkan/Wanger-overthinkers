"""Database schema. See docs/architecture/data-model.md for the full outline."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    LargeBinary,
    MetaData,
    String,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from backend.infrastructure.persistence.encryption import EncryptedText


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def _account() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)


def _account_key() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True)


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _time() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True))


def _optional_time() -> Mapped[datetime | None]:
    return mapped_column(DateTime(timezone=True))


# --- Identity. No private content and no row-level security: sign-in reads these tables
# --- before it knows the account.


class Account(Base):
    """A person's product account. Holds no login identifiers and no private content."""

    __tablename__ = "accounts"
    __table_args__ = (CheckConstraint("status IN ('active', 'deactivated')", name="status_valid"),)

    id: Mapped[uuid.UUID] = _id()
    status: Mapped[str] = mapped_column(server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountIdentity(Base):
    """Links an account to an external login, so the auth provider stays replaceable."""

    __tablename__ = "account_identities"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _account()
    provider: Mapped[str]
    subject: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PasswordCredential(Base):
    __tablename__ = "password_credentials"

    account_id: Mapped[uuid.UUID] = _account_key()
    password_hash: Mapped[str]
    recovery_hash: Mapped[str]


class LoginSession(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[uuid.UUID] = _account()
    created_at: Mapped[datetime] = _now()
    expires_at: Mapped[datetime] = _time()


class TelegramLinkCode(Base):
    __tablename__ = "telegram_link_codes"

    code_hash: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[uuid.UUID] = _account()
    expires_at: Mapped[datetime] = _time()


# --- Private content. Row-level security limits every query to the current account.


class AccountKey(Base):
    """The account's data key, encrypted with the master key. See backend/core/crypto.py."""

    __tablename__ = "account_keys"

    account_id: Mapped[uuid.UUID] = _account_key()
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)


class Profile(Base):
    __tablename__ = "profiles"

    account_id: Mapped[uuid.UUID] = _account_key()
    locale: Mapped[str] = mapped_column(server_default="en")
    country: Mapped[str | None]
    # Defaults for new conversations, from the optional first-run questions.
    default_role: Mapped[str] = mapped_column(server_default="listener")
    default_techniques: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    onboarded: Mapped[bool] = mapped_column(server_default=false())
    # The AI never sees messages older than this. Set when a memory is deleted, so that
    # "deleted" also covers the words the memory came from.
    memory_cutoff_at: Mapped[datetime | None] = _optional_time()


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("id", "account_id"),)

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _account()
    title: Mapped[str | None] = mapped_column(EncryptedText)
    role: Mapped[str] = mapped_column(server_default="listener")
    techniques: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    # Opened by the Active Companion and not answered yet.
    is_open_checkin: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now()


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        # Composite keys make the database reject links across accounts.
        ForeignKeyConstraint(
            ["conversation_id", "account_id"],
            ["conversations.id", "conversations.account_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "account_id"),
        CheckConstraint("author IN ('user', 'assistant')", name="author_valid"),
        CheckConstraint("rating IN (-1, 1)", name="rating_valid"),
        Index("ix_messages_conversation_id_position", "conversation_id", "position"),
    )

    id: Mapped[uuid.UUID] = _id()
    position: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    conversation_id: Mapped[uuid.UUID]
    account_id: Mapped[uuid.UUID] = _account()
    author: Mapped[str]
    content: Mapped[str] = mapped_column(EncryptedText)
    rating: Mapped[int | None]
    created_at: Mapped[datetime] = _now()


class Consent(Base):
    """Append-only history of grants and withdrawals; the latest row per category counts."""

    __tablename__ = "consents"
    __table_args__ = (UniqueConstraint("id", "account_id", "category"),)

    id: Mapped[uuid.UUID] = _id()
    position: Mapped[int] = mapped_column(BigInteger, Identity(always=True))
    account_id: Mapped[uuid.UUID] = _account()
    category: Mapped[str]
    granted: Mapped[bool]
    wording_version: Mapped[str]
    created_at: Mapped[datetime] = _now()


class Memory(Base):
    __tablename__ = "memories"
    __table_args__ = (
        CheckConstraint(
            "(sensitive_category IS NULL) = (consent_id IS NULL)", name="sensitive_needs_consent"
        ),
        CheckConstraint(
            "kind IN ('user_statement', 'observation', 'hypothesis')", name="kind_valid"
        ),
        CheckConstraint("confidence IN ('low', 'medium', 'high')", name="confidence_valid"),
        ForeignKeyConstraint(
            ["consent_id", "account_id", "sensitive_category"],
            ["consents.id", "consents.account_id", "consents.category"],
        ),
        ForeignKeyConstraint(
            ["source_message_id", "account_id"],
            ["messages.id", "messages.account_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["source_conversation_id", "account_id"],
            ["conversations.id", "conversations.account_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["scope_conversation_id", "account_id"],
            ["conversations.id", "conversations.account_id"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _account()
    kind: Mapped[str]
    content: Mapped[str] = mapped_column(EncryptedText)
    confidence: Mapped[str]
    # NULL means not sensitive.
    sensitive_category: Mapped[str | None]
    consent_id: Mapped[uuid.UUID | None]
    # Provenance. Deleting the source deletes the memory.
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    source_conversation_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    # NULL means usable in every conversation.
    scope_conversation_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    paused: Mapped[bool] = mapped_column(server_default=false())
    expires_at: Mapped[datetime | None] = _optional_time()
    corrected_at: Mapped[datetime | None] = _optional_time()
    created_at: Mapped[datetime] = _now()


class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'done', 'dropped')", name="status_valid"),
    )

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _account()
    title: Mapped[str] = mapped_column(EncryptedText)
    next_step: Mapped[str] = mapped_column(EncryptedText)
    status: Mapped[str] = mapped_column(server_default="open")
    # Off unless the user turns it on for this goal.
    share_with_assistant: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = _now()
    finished_at: Mapped[datetime | None] = _optional_time()


class Exercise(Base):
    __tablename__ = "exercises"
    __table_args__ = (
        CheckConstraint("tension_before BETWEEN 0 AND 10", name="before_valid"),
        CheckConstraint("tension_after BETWEEN 0 AND 10", name="after_valid"),
    )

    id: Mapped[uuid.UUID] = _id()
    account_id: Mapped[uuid.UUID] = _account()
    kind: Mapped[str]
    answers: Mapped[str] = mapped_column(EncryptedText)  # JSON object
    tension_before: Mapped[int | None]
    tension_after: Mapped[int | None]
    created_at: Mapped[datetime] = _now()


class Companion(Base):
    __tablename__ = "companion_settings"

    account_id: Mapped[uuid.UUID] = _account_key()
    enabled: Mapped[bool]
    telegram: Mapped[bool]
    every_days: Mapped[int]
    from_hour: Mapped[int]
    to_hour: Mapped[int]
    timezone: Mapped[str]
    last_checkin_at: Mapped[datetime | None] = _optional_time()


# --- Operations. Metadata only.


class AiUsage(Base):
    __tablename__ = "ai_usage"

    id: Mapped[uuid.UUID] = _id()
    # Costs stay on the books after an account is deleted, without the link to a person.
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), index=True
    )
    purpose: Mapped[str] = mapped_column(server_default="reply")
    provider: Mapped[str]
    model: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_micro_usd: Mapped[int] = mapped_column(BigInteger)
    settled: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class RiskCount(Base):
    """How often screening triggered per day. Deliberately not linked to accounts."""

    __tablename__ = "risk_counts"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    tier: Mapped[str] = mapped_column(primary_key=True)
    count: Mapped[int]


class DeletionTombstone(Base):
    """Written by a trigger, so a restored backup can delete the same rows again."""

    __tablename__ = "deletion_tombstones"

    table_name: Mapped[str] = mapped_column(primary_key=True)
    row_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    deleted_at: Mapped[datetime] = _now()


ROW_LEVEL_SECURITY_TABLES = (
    "account_keys",
    "profiles",
    "conversations",
    "messages",
    "consents",
    "memories",
    "goals",
    "exercises",
    "companion_settings",
)
TOMBSTONE_TABLES = ("accounts", "conversations", "messages", "memories", "goals", "exercises")
