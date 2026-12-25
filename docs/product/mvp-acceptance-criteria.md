# MVP Acceptance Criteria

**Status:** Draft for owner review. The MVP is the result of M2 and M3; opening it to real users also requires M4 and M5.

## Accounts (M2)
- [ ] A person can sign up, sign in, sign out, and end all sessions.
- [ ] Sign-up requires confirming age 18 or older.
- [ ] Replacing the auth provider touches only its adapter.
- [ ] Telegram links with a single-use code that expires, and can be unlinked.

## Conversation (M2)
- [ ] The same account can continue a conversation on web and Telegram.
- [ ] Replies stream on the web; a provider timeout gives a clear, retryable error and loses no user message.
- [ ] Persian and English work throughout, including layout direction.
- [ ] Web flows work by keyboard and meet WCAG 2.2 AA.
- [ ] Switching AI provider needs configuration only; adapters pass the same contract tests.

## Cost (M2)
- [ ] Every AI request records tokens and estimated cost.
- [ ] Per-user and global limits are checked **before** calling the provider; at the limit, no paid call is made.
- [ ] Safety resources stay available when a budget is exhausted.

## Memory (M3)
- [ ] The user can inspect, correct, export (readable and JSON), and delete every memory.
- [ ] A sensitive memory cannot be stored without a matching consent; revoking consent removes it from use at once.
- [ ] Hypotheses are visibly labelled as such.
- [ ] Account deletion leaves no private rows, verified by a test over every private table.

## Security (M2–M3)
- [ ] For every endpoint, a test proves one user cannot read or change another user's data.
- [ ] Logs contain no message content, tokens, or secrets.

## Safety baseline before any real user
- [ ] Emergency resources are reachable from every conversation screen.
- [ ] The M4 risk workflow has been reviewed by a qualified specialist. Until then, use synthetic accounts only.

## Budget ceiling
Proposed values; **the owner must confirm them before the first paid AI call.**

| Limit | Proposal |
| --- | --- |
| Total AI spend | USD 20 per month, hard stop |
| AI spend per free user | USD 0.02 per day |
| Hosting | USD 15 per month |

## Not in the MVP
Mobile and desktop apps, public API, billing, connectors, voice, local models, Active Companion.
