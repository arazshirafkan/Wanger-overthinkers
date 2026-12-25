# Wanger Overthinkers

**A privacy-first, multilingual personal AI companion.**

Designed first for people who overthink: helping users distinguish facts from assumptions, understand recurring thought patterns, manage uncertainty, make decisions, and turn reflection into useful action. Long-term direction: a broader personal assistant.

> **Status:** Engineering foundation (M1). The backend and web skeletons run; there are no accounts or conversations yet, and it is not ready for real users.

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

## Run it locally
Requires [uv](https://docs.astral.sh/uv/), Node.js 22.12+, and Docker (or your own PostgreSQL).

```sh
cp .env.example .env
make setup      # install locked dependencies
make database   # start PostgreSQL
make migrate    # create the schema
make api        # http://127.0.0.1:8000
make web        # http://localhost:5173 (in a second terminal)
```

`make check` runs everything CI runs; `make format` fixes formatting. The integration tests **erase** the database in `TEST_DATABASE_URL`, whose name must end in `_test`.

## Repository map
- `backend`: API, domain core, persistence and migrations
- `apps/web`: web client (Persian and English)
- `tests`: backend unit and integration tests
- `infrastructure`: local database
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
- [x] Technology stack proposed in ADRs 0004–0006
- [x] MVP acceptance criteria, data model, and data-flow map drafted
- [x] Backend and web skeletons, migrations, tests, CI
- [ ] Owner review of the proposals, threat model, privacy, and budget
- [ ] Accounts and conversation (M2)

Wanger ecosystem. Proprietary project; no open-source license is granted.
