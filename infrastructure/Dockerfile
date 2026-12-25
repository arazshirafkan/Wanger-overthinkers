FROM node:22-slim AS web
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web ./
RUN npm run build

FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PATH="/app/.venv/bin:$PATH" WEB_DIST=/app/web
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY alembic.ini ./
COPY backend backend
COPY apps/__init__.py apps/__init__.py
COPY apps/telegram apps/telegram
COPY --from=web /web/dist web
RUN useradd --system app
USER app
EXPOSE 8000
# One process on purpose: rate limits live in its memory.
# Migrations are a separate step, because this process must not be able to change the schema.
CMD ["uvicorn", "backend.api.app:create_app", "--factory", "--host", "0.0.0.0"]
