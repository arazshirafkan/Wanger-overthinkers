"""Accounts, sign-in and Telegram links.

This is the replaceable identity adapter of ADR 0007: everything outside this file and
backend/api/auth.py knows only an account ID.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from backend.core.secrets import hash_token, new_token
from backend.core.types import Locale
from backend.infrastructure.persistence.database import Database
from backend.infrastructure.persistence.models import (
    Account,
    AccountIdentity,
    LoginSession,
    PasswordCredential,
    Profile,
    TelegramLinkCode,
)

SESSION_LIFETIME = timedelta(days=30)
LINK_CODE_LIFETIME = timedelta(minutes=10)
PASSWORD = "password"  # noqa: S105 - an identity provider name
TELEGRAM = "telegram"

_hasher = PasswordHasher()
# Verified when the username is unknown, so both cases take equally long.
_UNKNOWN_USER_HASH = _hasher.hash(new_token())


class UsernameTakenError(Exception):
    pass


class DeactivatedError(Exception):
    pass


async def _hash_password(password: str) -> str:
    return await asyncio.to_thread(_hasher.hash, password)


async def _verify_password(password_hash: str, password: str) -> bool:
    try:
        return await asyncio.to_thread(_hasher.verify, password_hash, password)
    except VerificationError:
        return False


class AccountStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def sign_up(
        self, username: str, password: str, locale: Locale, country: str | None = None
    ) -> tuple[UUID, str]:
        """Return the account ID and its recovery code, which is shown only once."""
        password_hash = await _hash_password(password)
        recovery_code = new_token()
        try:
            async with self._database.system() as session:
                account = Account()
                session.add(account)
                await session.flush()
                session.add(
                    AccountIdentity(account_id=account.id, provider=PASSWORD, subject=username)
                )
                session.add(
                    PasswordCredential(
                        account_id=account.id,
                        password_hash=password_hash,
                        recovery_hash=hash_token(recovery_code),
                    )
                )
        except IntegrityError:
            raise UsernameTakenError from None
        async with self._database.account(account.id) as session:
            session.add(Profile(account_id=account.id, locale=locale, country=country))
        return account.id, recovery_code

    async def check_password(self, username: str, password: str) -> UUID | None:
        async with self._database.system() as session:
            found = (
                await session.execute(
                    select(PasswordCredential.account_id, PasswordCredential.password_hash)
                    .join(
                        AccountIdentity, AccountIdentity.account_id == PasswordCredential.account_id
                    )
                    .where(AccountIdentity.provider == PASSWORD)
                    .where(AccountIdentity.subject == username)
                )
            ).one_or_none()
        account_id, password_hash = found or (None, _UNKNOWN_USER_HASH)
        return account_id if await _verify_password(password_hash, password) else None

    async def sign_in(self, account_id: UUID, *, reactivate: bool = False) -> str:
        token = new_token()
        async with self._database.system() as session:
            account = await session.get_one(Account, account_id)
            if account.status == "deactivated":
                if not reactivate:
                    raise DeactivatedError
                account.status = "active"
            now = datetime.now(UTC)
            await session.execute(
                delete(LoginSession)
                .where(LoginSession.account_id == account_id)
                .where(LoginSession.expires_at <= now)
            )
            session.add(
                LoginSession(
                    token_hash=hash_token(token),
                    account_id=account_id,
                    expires_at=now + SESSION_LIFETIME,
                )
            )
        return token

    async def account_for_session(self, token: str) -> UUID | None:
        async with self._database.system() as session:
            return await session.scalar(
                select(LoginSession.account_id)
                .join(Account, Account.id == LoginSession.account_id)
                .where(LoginSession.token_hash == hash_token(token))
                .where(LoginSession.expires_at > datetime.now(UTC))
                .where(Account.status == "active")
            )

    async def sign_out(self, token: str) -> None:
        async with self._database.system() as session:
            await session.execute(
                delete(LoginSession).where(LoginSession.token_hash == hash_token(token))
            )

    async def sign_out_everywhere(self, account_id: UUID) -> None:
        async with self._database.system() as session:
            await session.execute(delete(LoginSession).where(LoginSession.account_id == account_id))

    async def recover(self, username: str, recovery_code: str, new_password: str) -> str | None:
        """Set a new password, end all sessions, and return a fresh recovery code."""
        password_hash = await _hash_password(new_password)
        next_code = new_token()
        async with self._database.system() as session:
            account_id = await session.scalar(
                update(PasswordCredential)
                .where(PasswordCredential.recovery_hash == hash_token(recovery_code))
                .where(PasswordCredential.account_id == AccountIdentity.account_id)
                .where(AccountIdentity.provider == PASSWORD)
                .where(AccountIdentity.subject == username)
                .values(password_hash=password_hash, recovery_hash=hash_token(next_code))
                .returning(PasswordCredential.account_id)
                .execution_options(synchronize_session=False)
            )
            if account_id is None:
                return None
            await session.execute(delete(LoginSession).where(LoginSession.account_id == account_id))
        return next_code

    async def username(self, account_id: UUID) -> str:
        async with self._database.system() as session:
            return (
                await session.scalars(
                    select(AccountIdentity.subject)
                    .where(AccountIdentity.account_id == account_id)
                    .where(AccountIdentity.provider == PASSWORD)
                )
            ).one()

    async def deactivate(self, account_id: UUID) -> None:
        async with self._database.system() as session:
            await session.execute(
                update(Account).where(Account.id == account_id).values(status="deactivated")
            )
            await session.execute(delete(LoginSession).where(LoginSession.account_id == account_id))

    async def delete(self, account_id: UUID) -> None:
        """Foreign keys remove every row that belongs to the account."""
        async with self._database.system() as session:
            await session.execute(delete(Account).where(Account.id == account_id))

    # --- Telegram

    async def create_telegram_code(self, account_id: UUID) -> str:
        code = new_token()
        async with self._database.system() as session:
            await session.execute(
                delete(TelegramLinkCode).where(TelegramLinkCode.account_id == account_id)
            )
            session.add(
                TelegramLinkCode(
                    code_hash=hash_token(code),
                    account_id=account_id,
                    expires_at=datetime.now(UTC) + LINK_CODE_LIFETIME,
                )
            )
        return code

    async def peek_telegram_code(self, code: str) -> str | None:
        """The username a code belongs to, so the user can confirm before linking."""
        async with self._database.system() as session:
            account_id = await session.scalar(
                select(TelegramLinkCode.account_id)
                .where(TelegramLinkCode.code_hash == hash_token(code))
                .where(TelegramLinkCode.expires_at > datetime.now(UTC))
            )
        return await self.username(account_id) if account_id else None

    async def link_telegram(self, code: str, telegram_user_id: int) -> bool:
        """Use up the code. Replaces earlier links of this account and this Telegram user."""
        async with self._database.system() as session:
            account_id = await session.scalar(
                delete(TelegramLinkCode)
                .where(TelegramLinkCode.code_hash == hash_token(code))
                .where(TelegramLinkCode.expires_at > datetime.now(UTC))
                .returning(TelegramLinkCode.account_id)
            )
            if account_id is None:
                return False
            subject = str(telegram_user_id)
            await session.execute(
                delete(AccountIdentity)
                .where(AccountIdentity.provider == TELEGRAM)
                .where(AccountIdentity.account_id == account_id)
            )
            await session.execute(
                insert(AccountIdentity)
                .values(account_id=account_id, provider=TELEGRAM, subject=subject)
                .on_conflict_do_update(
                    index_elements=["provider", "subject"], set_={"account_id": account_id}
                )
            )
        return True

    async def unlink_telegram(self, account_id: UUID) -> None:
        async with self._database.system() as session:
            await session.execute(
                delete(AccountIdentity)
                .where(AccountIdentity.provider == TELEGRAM)
                .where(AccountIdentity.account_id == account_id)
            )

    async def account_for_telegram(self, telegram_user_id: int) -> UUID | None:
        async with self._database.system() as session:
            return await session.scalar(
                select(AccountIdentity.account_id)
                .join(Account, Account.id == AccountIdentity.account_id)
                .where(AccountIdentity.provider == TELEGRAM)
                .where(AccountIdentity.subject == str(telegram_user_id))
                .where(Account.status == "active")
            )

    async def telegram_links(self) -> list[tuple[UUID, int]]:
        async with self._database.system() as session:
            rows = await session.execute(
                select(AccountIdentity.account_id, AccountIdentity.subject)
                .join(Account, Account.id == AccountIdentity.account_id)
                .where(AccountIdentity.provider == TELEGRAM)
                .where(Account.status == "active")
            )
            return [(account_id, int(subject)) for account_id, subject in rows]

    async def is_telegram_linked(self, account_id: UUID) -> bool:
        async with self._database.system() as session:
            found = await session.scalar(
                select(AccountIdentity.id)
                .where(AccountIdentity.provider == TELEGRAM)
                .where(AccountIdentity.account_id == account_id)
            )
        return found is not None
