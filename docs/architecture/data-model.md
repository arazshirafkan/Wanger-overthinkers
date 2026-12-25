# Data Model Outline

**Status:** Accounts exist in the schema. Everything else is a proposal to refine in its milestone.

## Implemented (M1)
| Table | Purpose |
| --- | --- |
| `accounts` | Product account: ID, status (`active`, `deactivated`), creation time. No login identifiers. |
| `account_identities` | External login (`provider`, `subject`) linked to one account. Replacing the auth provider changes only this table. |

## Planned
| Table | Milestone | Notes |
| --- | --- | --- |
| `profiles` | M2 | Locale and preferences; optional fields only. |
| `sessions` | M2 | Store token hashes, never tokens. |
| `telegram_link_codes` | M2 | Hashed, single-use, short-lived. |
| `conversations`, `messages` | M2 | Private content. |
| `ai_usage` | M2 | Tokens and cost per request; no content. Enforces budgets. |
| `consents` | M3 | Append-only grants and revocations, separate from the content they cover. |
| `memories` | M3 | See below. |
| `deletion_tombstones` | M3 | IDs and times only; reapplied after a backup restore. |

## Memory record (ADR 0003)
- `kind`: `user_statement`, `observation`, or `hypothesis`. A hypothesis never becomes a statement unless the user confirms it.
- `source_message_ids`, `created_at`, `confidence`, `scope`.
- `sensitivity`: `normal` or `sensitive`; unknown counts as `sensitive`.
- `consent_id`: required by a database constraint when `sensitive`.
- `state`: `proposed`, `active`, `corrected`, or `expired`. Deletion removes the row; it is not a state.

## Rules
1. Every private table has a non-null `account_id`, and every query filters on it. Row-level security is the second barrier.
2. Deleting an account deletes its private rows in one transaction.
3. Correcting or deleting a message also re-evaluates memories derived from it.
4. A tombstone stops a restored backup from reviving a row. It cannot tell whether the model later re-infers the same content, because keeping that content or its hash would break ADR 0003. **Open question for M3:** how to prevent silent reconstruction; one option is to never re-extract from messages older than the deletion.
