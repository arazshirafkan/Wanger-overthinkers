# Initial Threat Model

**Status:** Baseline; expand before public beta.

## Assets
Credentials/tokens, conversations, sensitive memory, consent records, reports, integration tokens, billing data, provider secrets, audit records, backups.

## Threats
Account takeover; API abuse and cost exhaustion; prompt injection in messages or connected sources; cross-user data leakage; insider misuse; compromised dependencies/CI; provider outage; accidental deletion or backup exposure; incorrect crisis-risk classification.

## Baseline mitigations
Least privilege; strong authentication; per-user authorization; rate and spend limits; secret rotation; encryption in transit/at rest; redacted logs; audited privileged access; dependency scanning; code review; tenant-isolation tests; backup restore tests; incident response; tool permission boundaries; safety evaluation for false positives and negatives.

## Emergency access
Handle spam and abuse first with metadata, rate limits, and account controls. Conversation-content access is exceptional, purpose-bound, minimum necessary, time-limited, independently approved where feasible, immutably audited, and disclosed when safe and lawful.

## Before public beta
Data-flow map, privacy impact assessment, tenant isolation tests, export/deletion tests, security review, incident plan, restore drill, and specialist-reviewed safety evaluation.
