# Repository Folder Map

Add folders when meaningful code exists; do not create empty scaffolding.

```text
.github/                 CI and contribution templates
apps/web/                Web client
apps/telegram/           Telegram adapter/client and operator alerts
backend/api/             HTTP/API boundary
backend/core/            Settings, logging, primitives
backend/services.py      Wiring shared by API and Telegram
backend/maintenance.py   Operator commands
backend/modules/         Modular monolith modules
backend/infrastructure/  Persistence and provider adapters
tests/unit/              Unit tests
tests/integration/       Integration tests
tests/security/          Security tests
tests/safety/            Sentences for the safety checks, and their evaluation
apps/web/e2e/            Browser tests
infrastructure/          Container image, Compose files, HTTPS, backups
docs/                    Product and engineering documentation
```
Never commit secrets, databases, uploads, or production data.
