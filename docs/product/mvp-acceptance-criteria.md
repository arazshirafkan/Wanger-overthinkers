# MVP Acceptance Criteria

**Status:** Accepted by the owner on 2026-12-25. A ticked box means that an automated test covers it. The MVP is the result of M2 and M3; opening it to real users also requires M4 and M5.

## Accounts (M2)
- [x] A person can sign up, sign in, sign out, and end all sessions.
- [x] Sign-up requires confirming age 18 or older.
- [x] Replacing the auth provider touches only its adapter.
- [x] Telegram links with a single-use code that expires, and can be unlinked.

## Conversation (M2)
- [x] The same account can continue a conversation on web and Telegram.
- [x] Replies arrive over one stream, after a safety check; a provider timeout gives a clear, retryable error and loses no user message.
- [x] Persian and English work throughout, including layout direction.
- [ ] Web flows work by keyboard and meet WCAG 2.2 AA. (Built with labels, focus styles and live regions; no audit yet.)
- [x] Switching AI provider needs configuration only; adapters pass the same contract tests.

## Cost (M2)
- [x] Every AI request records tokens and estimated cost.
- [x] Per-user and global limits are checked **before** calling the provider; at the limit, no paid call is made.
- [x] Safety resources stay available when a budget is exhausted.

## Memory (M3)
- [x] The user can inspect, correct, export (readable and JSON), and delete every memory.
- [x] A sensitive memory cannot be stored without a matching consent; revoking consent removes it from use at once.
- [x] Hypotheses are visibly labelled as such.
- [x] Account deletion leaves no private rows, verified by a test over every private table.

## Security (M2–M3)
- [x] For every endpoint, a test proves one user cannot read or change another user's data.
- [x] Logs contain no message content, tokens, or secrets.

## Safety baseline before any real user
- [x] Emergency resources are reachable from every conversation screen.
- [ ] The M4 risk workflow has been reviewed by a qualified specialist. Until then, use synthetic accounts only.

## Budget ceiling
The owner decided: **everything must be free.** `AI_MONTHLY_BUDGET_USD` defaults to 0, which makes a paid call impossible (ADR 0008). Raising it is an owner decision.

## Added after the MVP
Goals, written exercises, the personal 30-day report, and optional first-run questions (PRD).

## Not in the MVP
Mobile and desktop apps, public API, billing, connectors, voice.
