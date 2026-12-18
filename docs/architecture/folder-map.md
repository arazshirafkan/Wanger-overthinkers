# Repository Folder Map

Add folders when meaningful code exists; do not create empty scaffolding.

```text
.github/                 CI and contribution templates
apps/web/                Web client
apps/telegram/           Telegram adapter/client
backend/api/             HTTP/API boundary
backend/core/            Domain primitives
backend/modules/         Modular monolith modules
backend/infrastructure/  Persistence and provider adapters
packages/contracts/      Versioned contracts
packages/shared/         Truly shared code
tests/unit/              Unit tests
tests/integration/       Integration tests
tests/security/          Security tests
tests/e2e/               End-to-end tests
infrastructure/          Deployment and monitoring
scripts/                 Development and maintenance scripts
docs/                    Product and engineering documentation
```
Never commit secrets, databases, uploads, or production data.
