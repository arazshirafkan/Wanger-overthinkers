# Delivery Roadmap

Milestone-based; no dates promised. Do not start a later milestone until exit criteria are met.

## M0 — Foundation
- [x] Private repository and product brief.
- [x] Initial architecture and ADRs.
- [x] Stack proposed in ADRs 0004–0006.
- [x] Drafts: data model outline, data-flow map, MVP acceptance criteria, implementation plan (below).
- [ ] Owner review: accept the ADRs and drafts, review the threat model, confirm the budget ceiling.
**Exit:** reviewed stack, data model outline, threat model, implementation plan.

## M1 — Engineering foundation
Backend/web skeleton, formatting/lint/type checks/tests/CI, local setup, migrations, health checks. **Exit:** reproducible setup and passing CI.

Implemented ahead of the M0 owner review, because the skeleton is cheap to change and makes the proposed stack reviewable. M2 must not start before that review.

## M2 — Accounts and conversation
Auth behind replaceable identity adapter, authorization, web chat, Telegram linking, provider-neutral AI gateway, cost limits. **Exit:** end-to-end conversations with synthetic accounts and bounded spend.

Implementation order:
1. ADR for auth; accounts module, sessions, row-level security, cross-user isolation tests.
2. AI gateway contract with a deterministic fake provider; usage records and hard limits.
3. Conversations API and web chat on the fake provider.
4. First real provider adapter, only after the budget is confirmed.
5. Telegram adapter and secure linking.

## M3 — Memory and personalization
Memory provenance, explicit sensitive-data consent, correction/export/deletion, personalities and techniques. **Exit:** lifecycle and cross-user isolation tests pass.

## M4 — Safety and Active Companion
Risk workflows, localized resources, specialist review, safety evaluation, opt-in scheduling and revocable connector permissions. **Exit:** documented safety/privacy/security approval before beta.

## M5 — Closed beta
Limited adult test group, synthetic or explicitly consented data, monitor quality/safety/cost/reliability, fix critical issues.

## M6 — Public limited release
Terms/privacy notices, support and incident processes, spend limits, abuse prevention, monitoring. Essential safety resources remain free.

## M7 — Expansion
Mobile/desktop, Wanger shared services, integrations, developer API/SDK, self-hosted models and hybrid infrastructure when justified.
