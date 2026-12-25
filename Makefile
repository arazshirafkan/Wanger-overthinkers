TEST_DATABASE_URL ?= postgresql://wanger:local-only@127.0.0.1:5432/wanger_test
export TEST_DATABASE_URL

.PHONY: setup database migrate api web telegram app format check check-backend check-web e2e

setup: ## Install all dependencies exactly as locked
	uv sync --locked
	npm --prefix apps/web ci

env: ## Create .env with an encryption key, or add the key to yours
	infrastructure/create-env.sh

database: env ## Start local PostgreSQL
	$(COMPOSE) up --wait

migrate: ## Bring the database schema up to date
	uv run alembic upgrade head
	uv run python -m backend.maintenance runtime-user

api: ## Run the API on http://127.0.0.1:8000
	uv run uvicorn backend.api.app:create_app --factory --reload --reload-dir backend

web: ## Run the web client on http://localhost:5173
	npm --prefix apps/web run dev

telegram: ## Run the Telegram bot (needs TELEGRAM_BOT_TOKEN)
	uv run python -m apps.telegram

app: env ## Run everything in containers on http://localhost:8000
	$(COMPOSE) --profile app up --build

e2e: ## Browser tests against the real API and build
	npm --prefix apps/web run build
	npm --prefix apps/web run e2e

evaluate: ## Measure the safety checks with the model configured in .env
	uv run python -m tests.safety.evaluate

format:
	uv run ruff check --fix .
	uv run ruff format .
	npm --prefix apps/web run format

check: check-backend check-web ## Everything CI runs

check-backend:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run lint-imports
	uv run pytest

check-web:
	npm --prefix apps/web run format:check
	npm --prefix apps/web run lint
	npm --prefix apps/web run build
	npm --prefix apps/web test
