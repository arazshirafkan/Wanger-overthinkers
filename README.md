# Wanger Overthinkers

**A privacy-first, multilingual personal AI companion.**

Designed first for people who overthink: helping users distinguish facts from assumptions, understand recurring thought patterns, manage uncertainty, make decisions, and turn reflection into useful action. Long-term direction: a broader personal assistant.

> **Status:** Planning and architecture. No production application is implemented yet.

## Principles
- User autonomy over AI dependence.
- Privacy, data minimization, and informed consent by default.
- Sensitive memories require explicit, granular consent.
- Memory must be inspectable, correctable, exportable, and deletable.
- Model-generated hypotheses are not facts or diagnoses.
- Safety is a dedicated, tested system, not merely a prompt.
- Provider-independent AI integration.
- Modular architecture before microservices.

## Initial MVP
A shared backend, web application, and Telegram client. Establish authentication, conversations, provider abstraction, cost controls, and consent-aware memory foundations. Mobile, desktop, public API, advanced integrations, and local models are later milestones.

## Repository map
- `docs/product`: product requirements
- `docs/architecture`: system design
- `docs/decisions`: Architecture Decision Records
- `docs/security`: threat model
- `docs/privacy`: data governance
- `docs/roadmap`: delivery milestones

Implementation directories are added when real code is ready. Initial backend style: modular monolith with explicit boundaries. Do not introduce microservices without a demonstrated need.

Never commit secrets, real user conversations, production personal data, or unredacted incident material.

## Current status
- [x] Private repository created
- [x] Product and architecture baseline documented
- [ ] Select technology stack through ADRs
- [ ] Complete threat model and privacy review
- [ ] Define MVP acceptance criteria
- [ ] Begin implementation

Wanger ecosystem. Proprietary project; no open-source license is granted.
