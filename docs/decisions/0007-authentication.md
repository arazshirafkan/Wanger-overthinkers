# ADR 0007: Username, password and recovery code

- Status: Accepted (2026-12-25)
- Date: 2026-12-25

## Context
The MVP needs sign-in before the central Wanger identity exists. It must cost nothing and collect little, because an email or phone number would link a real person to very private conversations.

## Options
1. **Username and password, with a recovery code:** free, no personal identifier, no third party.
2. **Email links or SMS:** familiar recovery, but needs a paid or limited sender and stores an identifier.
3. **Google sign-in:** free, but tells Google who uses this product and needs a public domain.

## Decision
Option 1. Passwords use Argon2id. The recovery code is random, shown once, stored as a hash and replaced after use. Sessions are random tokens, stored as hashes, in `HttpOnly`, `SameSite=Strict` cookies for 30 days.

The rest of the system knows only an account ID. The adapter is `backend/infrastructure/persistence/accounts.py` and `backend/api/auth.py`; Telegram is one more row in `account_identities`.

Linking Telegram takes two steps: opening the link shows whose account it is, and a second command confirms. Otherwise a stranger's link could make someone write into the stranger's account.

## Consequences
Someone who loses both password and recovery code loses the account. Nobody can restore it, including us. The interface says so at sign-up.

## Revisit when
The Wanger identity is available, or beta users lose access too often.
