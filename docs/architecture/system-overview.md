# System Architecture Overview

**Status:** Implemented for modules 1–8, 10 (Telegram only) and part of 11. Billing does not exist. Stack: ADRs 0004–0008.

## Style
Start as a modular monolith with explicit internal contracts and one backend deployment. Extract services only for demonstrated scaling, security isolation, availability, or team-ownership needs.

## Logical modules
1. Clients: web and Telegram first; mobile, desktop, API later.
2. API/application: validation, auth boundary, authorization, rate limits, orchestration.
3. Conversation: lifecycle, messages, context assembly, preferences.
4. AI gateway: provider adapters, normalized contracts, routing, timeout/retry, capability metadata, token/cost accounting.
5. Memory: consent-aware lifecycle, provenance, confidence, review, expiry, export, deletion.
6. Behavior: personalities and composable techniques.
7. Safety: risk workflows, policy decisions, localized resources, audit events.
8. Account: product profile and adapter to Wanger identity.
9. Billing/entitlements: future shared Wanger integration.
10. Integrations: scoped user-authorized connectors and revocation.
11. Operations: logs, metrics, tracing, audit, backups, incident response.

## Data boundaries
Separate identity from product profile and conversation data. Enforce per-user authorization at every access boundary. Keep private memory isolated across Wanger products. Keep consent records separate from authorized content. Do not log raw private messages by default. Define deletion propagation across primary storage, indexes, caches, exports, and backups.

## Initial deployment
One backend, one relational database, optional cache/queue only when justified, object storage only when needed. Avoid Kubernetes, microservices, event streaming, and multiple databases prematurely.

## Open choices
Central Wanger identity, hosting region, queue/cache, deployment, observability, encryption/key management. Record each choice in an ADR after evaluating cost, operational burden, security, and migration.
