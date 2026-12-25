# ADR 0009: Encrypted content and a restricted database user

- Status: Accepted (2026-12-25)
- Date: 2026-12-25

## Context
Anyone with the database, a backup or its administrator login could read every conversation. The app also connected as the owner of the tables, so a break-in could switch row-level security off.

## Decision
- Messages, titles, memories, goals and exercises are encrypted by the app with AES-256-GCM before they reach the database (`backend/core/crypto.py`).
- Every account has its own data key. It is stored encrypted with `DATA_ENCRYPTION_KEY`, which lives only in the environment. Deleting the account deletes its key.
- The app logs in as `wanger_runtime`. It owns nothing and can only act as `wanger_app`. In production the app refuses to start with a more powerful user. Migrations and maintenance use the owner's login.

## Consequences
- Losing `DATA_ENCRYPTION_KEY` means losing the content. Keep a copy apart from the backups.
- The database cannot search inside texts.
- This is **not** end-to-end encryption: the running service must read messages to answer them, so whoever controls the server and the key can too. Usernames, times, ratings, consent categories and usage stay readable.
- There is no command yet to change the master key.

## Revisit when
A managed key service is available, or the key may have leaked.
