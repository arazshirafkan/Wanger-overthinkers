# Wanger Overthinkers

**A privacy-first, multilingual personal AI companion.**

Designed first for people who overthink: helping users distinguish facts from assumptions, understand recurring thought patterns, manage uncertainty, make decisions, and turn reflection into useful action. Long-term direction: a broader personal assistant.

> **Status:** The MVP works end to end and runs for free on your own machine. **Do not open it to real users yet:** the safety workflow needs a qualified specialist and the legal texts need a lawyer. See the [roadmap](docs/roadmap/roadmap.md).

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

## Run it for free
With Docker only:

```sh
cp .env.example .env
make app        # http://localhost:8000
```

Replies come from a scripted demo until you connect a language model.

**A free language model on your own computer** ([Ollama](https://ollama.com), several GB of disk and memory):

```sh
docker compose -f infrastructure/compose.yaml --profile ai up --detach ollama
docker compose -f infrastructure/compose.yaml exec ollama ollama pull gemma3:4b
```

In `.env`, set `AI_PROVIDER=openai_compatible`, `AI_MODEL=gemma3:4b`, and `AI_BASE_URL=http://ollama:11434/v1` (or `http://localhost:11434/v1` when you run the API outside Docker). Restart the app. This small model makes mistakes, especially in Persian; a larger one gives better replies if your computer can run it.

**Telegram:** create a bot with [@BotFather](https://t.me/BotFather), put its token and username in `.env`, then run `make telegram`, or add `--profile telegram` to the Docker command. No public address is needed.

## Develop
Requires [uv](https://docs.astral.sh/uv/), Node.js 22.12+, and Docker (or your own PostgreSQL).

```sh
make setup      # install locked dependencies
make database   # start PostgreSQL
make migrate    # update the schema
make api        # http://127.0.0.1:8000
make web        # http://localhost:5173 (second terminal)
```

`make check` runs the static checks and tests; `make e2e` runs the browser tests; `make format` fixes formatting. Tests **erase** the database in `TEST_DATABASE_URL`, whose name must end in `_test`.

## Repository map
- `backend`: API, domain modules, persistence and migrations
- `apps/telegram`: Telegram client
- `apps/web`: web client (Persian and English)
- `tests`: backend unit and integration tests
- `infrastructure`: container image and Compose file
- `docs/product`: product requirements
- `docs/architecture`: system design
- `docs/decisions`: Architecture Decision Records
- `docs/security`: threat model
- `docs/privacy`: data governance
- `docs/safety`, `docs/operations`, `docs/legal`: safety workflow, runbook, draft notices
- `docs/roadmap`: delivery milestones

Backend style: modular monolith with explicit boundaries. Do not introduce microservices without a demonstrated need.

Never commit secrets, real user conversations, production personal data, or unredacted incident material.

Wanger ecosystem. Proprietary project: the source is publicly visible, but no open-source license is granted.
