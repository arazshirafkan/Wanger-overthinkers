# Initial Threat Model

**Status:** Baseline; expand before public beta.

## Assets
Credentials/tokens, conversations, sensitive memory, consent records, reports, integration tokens, billing data, provider secrets, audit records, backups.

## Threats
Account takeover; API abuse and cost exhaustion; prompt injection in messages or connected sources; cross-user data leakage; insider misuse; compromised dependencies/CI; provider outage; accidental deletion or backup exposure; incorrect crisis-risk classification.

## Baseline mitigations
Least privilege; strong authentication; per-user authorization; rate and spend limits; secret rotation; encryption in transit/at rest; redacted logs; audited privileged access; dependency scanning; code review; tenant-isolation tests; backup restore tests; incident response; tool permission boundaries; safety evaluation for false positives and negatives.

## Status of mitigations after M1
| Threat | In place | Next |
| --- | --- | --- |
| Data leakage through logs or errors | Metadata-only logs, redacted errors, tests | Same tests for each new module |
| Compromised dependencies/CI | Lockfiles, pinned actions, read-only CI token, Dependabot | Python vulnerability scan |
| Cross-user leakage | None; no private data yet | M2: authorization, row-level security, isolation tests |
| Cost exhaustion, API abuse | None; no AI calls yet | M2: hard spend limits, rate and request-size limits |
| Account takeover | None; no sign-in yet | M2: auth ADR |
| Prompt injection | None; no AI calls yet | M2: treat model output as untrusted; no tools without permission |

Do not expose the M1 build publicly: it has no rate limiting.

## Emergency access
Handle spam and abuse first with metadata, rate limits, and account controls. Conversation-content access is exceptional, purpose-bound, minimum necessary, time-limited, independently approved where feasible, immutably audited, and disclosed when safe and lawful.

## Before public beta
Data-flow map, privacy impact assessment, tenant isolation tests, export/deletion tests, security review, incident plan, restore drill, and specialist-reviewed safety evaluation.
