# ADR 0004: Python and FastAPI for the backend

- Status: Accepted (by the owner, 2026-12-25)
- Date: 2026-12-25

## Context
One backend serves web and Telegram (ADR 0001). Its main work is waiting on AI providers and the database, streaming replies, and enforcing privacy rules. The team is small and the budget near zero. Self-hosted models are a long-term goal.

## Options
1. **Python + FastAPI:** typed request validation, async streaming, the broadest AI and evaluation ecosystem. Typing is opt-in, so it must be enforced.
2. **TypeScript (NestJS or Fastify):** one language with the web client; a thinner ecosystem for model evaluation and self-hosting.
3. **Django:** mature auth and admin; the built-in admin works against "no routine human access to private content", and async streaming is less direct.

## Decision
Python 3.13, FastAPI, Pydantic, and `uv` with a committed lockfile. `mypy --strict`, Ruff, and pytest are required in CI. `import-linter` enforces the module boundaries from ADR 0001.

Dependencies point inwards: `api` → `infrastructure` → `modules` → `core`. Modules define the interfaces they need; infrastructure implements them.

## Consequences
Two languages in the repository. Types do not cross the HTTP boundary automatically: `apps/web/src/api.ts` is maintained by hand and the browser tests catch mismatches. Generate a contract when a second typed client appears.

## Revisit when
CPU-bound work dominates, or keeping two languages costs more than the AI ecosystem returns.
