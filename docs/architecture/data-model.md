# Data Model

**Status:** Implemented. `backend/infrastructure/persistence/models.py` is authoritative.

| Table | Holds | Row-level security |
| --- | --- | --- |
| `accounts`, `account_identities` | Status; external logins (password, Telegram) | No: read before the account is known |
| `password_credentials`, `sessions`, `telegram_link_codes` | Hashes only | No, same reason |
| `account_keys` | The account's data key, encrypted (ADR 0009) | Yes |
| `profiles` | Language, optional country, usual style, memory cutoff | Yes |
| `conversations`, `messages` | Private content, **encrypted**; optional rating | Yes |
| `consents` | Append-only grants and withdrawals per category | Yes |
| `memories` | See below; content **encrypted** | Yes |
| `goals`, `exercises` | Goals and written exercises, **encrypted** | Yes |
| `companion_settings` | Check-in schedule | Yes |
| `ai_usage` | Tokens and cost, no content | No |
| `risk_counts` | Screening hits per day, **not** linked to accounts | No |
| `deletion_tombstones` | Table, row ID, time | Not readable by the application |

## Memory record (ADR 0003)
- `kind`: `user_statement`, `observation` (reserved, not produced yet), or `hypothesis`. Only the user can turn a hypothesis into a statement.
- `sensitive_category`: empty means not sensitive. The API has no default, so the user always decides.
- `consent_id`: a constraint requires it for sensitive memories, and it must match account and category.
- Status is computed: `active`, `paused`, `expired`, `consent_withdrawn`. Deleting removes the row.

## Rules
1. The application logs in as `wanger_runtime` and acts as the role `wanger_app`. Neither owns the tables. A forgotten filter returns nothing instead of another person's rows.
2. Composite foreign keys make links across accounts impossible.
3. Deleting an account cascades to all its rows. `ai_usage` keeps the cost without the account.
4. Deleting a conversation or message deletes memories that came from it.
5. A withdrawn consent stops use at once. Granting it again does not revive older memories; the user saves each one again.
6. After a memory is deleted, the AI never sees messages from before that moment again, in replies or suggestions. The user still sees them.
7. Memory suggestions run only on request and are not stored.
