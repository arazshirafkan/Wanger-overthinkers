# Initial Threat Model

**Status:** Updated 2026-12-25 for the implemented system. Not independently reviewed.

## Assets
Credentials/tokens, conversations, sensitive memory, consent records, reports, integration tokens, billing data, provider secrets, audit records, backups.

## Threats
Account takeover; API abuse and cost exhaustion; prompt injection in messages or connected sources; cross-user data leakage; insider misuse; compromised dependencies/CI; provider outage; accidental deletion or backup exposure; incorrect crisis-risk classification.

## Baseline mitigations
Least privilege; strong authentication; per-user authorization; rate and spend limits; secret rotation; encryption in transit/at rest; redacted logs; audited privileged access; dependency scanning; code review; tenant-isolation tests; backup restore tests; incident response; tool permission boundaries; safety evaluation for false positives and negatives.

## Status of mitigations
| Threat | In place | Remaining |
| --- | --- | --- |
| Account takeover | Argon2id, hashed tokens, `HttpOnly` `SameSite=Strict` cookies, guess limits, end-all-sessions | No second factor. No email recovery, by design (ADR 0007) |
| API abuse, cost exhaustion | Rate, size and daily limits; atomic spend ceiling, USD 0 by default | Limits live in one process; needs a shared store before scaling out |
| Prompt injection | The model has no tools; suggestions need approval; output is rendered as plain text | Injected text can still distort a reply |
| Cross-user leakage | Ownership checks, row-level security, composite keys, tests over every endpoint | Independent review |
| Leaks through logs or errors | Metadata-only logs, uniform provider errors, tests | |
| Cross-site requests | Required custom header, no CORS, strict CSP | |
| Forced Telegram linking | Opening a link only names the account; linking needs a second command | |
| Compromised dependencies/CI | Lockfiles, pinned actions, read-only token, audits, Dependabot | Container images are pinned by tag, not digest |
| Insider misuse | No admin interface; operator commands show aggregates only | Database administrators can read content; it is not encrypted per user |
| Restored backup revives data | Tombstones and `after-restore` | A real restore drill on the production host |
| Wrong risk classification | Regression set, deliberately over-reports | Specialist review; model output is not screened |

Behind a reverse proxy, start Uvicorn with `--forwarded-allow-ips` set to the proxy. Otherwise all visitors share one rate limit.

## Emergency access
Handle spam and abuse first with metadata, rate limits, and account controls. Conversation-content access is exceptional, purpose-bound, minimum necessary, time-limited, independently approved where feasible, immutably audited, and disclosed when safe and lawful.

## Before public beta
Data-flow map, privacy impact assessment, tenant isolation tests, export/deletion tests, security review, incident plan, restore drill, and specialist-reviewed safety evaluation.
