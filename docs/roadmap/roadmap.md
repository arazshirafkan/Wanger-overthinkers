# Delivery Roadmap

Milestone-based; no dates promised. Do not start a later milestone until exit criteria are met.

## M0 — Foundation
- [x] Private repository and product brief.
- [x] Initial architecture and ADRs.
- [x] Stack proposed in ADRs 0004–0006.
- [x] Drafts: data model outline, data-flow map, MVP acceptance criteria, implementation plan (below).
- [x] Owner accepted the ADRs, drafts and a budget ceiling of USD 0 on 2026-12-25.
**Exit:** reviewed stack, data model outline, threat model, implementation plan.

## M1 — Engineering foundation
Backend/web skeleton, formatting/lint/type checks/tests/CI, local setup, migrations, health checks. **Exit:** reproducible setup and passing CI. **Status: done.**

## M2 — Accounts and conversation
Auth behind replaceable identity adapter, authorization, web chat, Telegram linking, provider-neutral AI gateway, cost limits. **Exit:** end-to-end conversations with synthetic accounts and bounded spend. **Status: code done**, with the scripted demo provider. Tried with a real self-hosted model (see ADR 0008). Still open: a trial with a real Telegram bot.

## M3 — Memory and personalization
Memory provenance, explicit sensitive-data consent, correction/export/deletion, personalities and techniques. **Exit:** lifecycle and cross-user isolation tests pass. **Status: done.**

## M4 — Safety and Active Companion
Risk workflows, localized resources, specialist review, safety evaluation, opt-in scheduling and revocable connector permissions. **Exit:** documented safety/privacy/security approval before beta. **Status: code done, exit NOT met.** The [three independent reviews](../safety/review-checklist.md) are missing: safety, privacy, security. The app refuses open sign-up in production until they are recorded. There are no connectors other than Telegram.

## M5 — Closed beta
Limited adult test group, synthetic or explicitly consented data, monitor quality/safety/cost/reliability, fix critical issues. **Status: blocked by M4.** Ready for it: invite-only sign-up, reply ratings, aggregate statistics, goals, exercises and the personal report. **A server and testers are still needed.**

## M6 — Public limited release
Terms/privacy notices, support and incident processes, spend limits, abuse prevention, monitoring. Essential safety resources remain free. **Status: blocked by M5.** Ready for it: spend and rate limits, HTTPS, daily backups, a restore drill in CI, alerts, incident procedures, drafts of the terms and privacy notice (need a lawyer).

## M7 — Expansion
Mobile/desktop, Wanger shared services, integrations, developer API/SDK, self-hosted models and hybrid infrastructure when justified. **Status: not started**, except support for self-hosted models. Nothing here is justified before real users exist.
