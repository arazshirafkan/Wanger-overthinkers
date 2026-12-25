import { defineConfig } from '@playwright/test'

const port = 8123
const root = '../..'

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: true,
  timeout: 20_000,
  use: { actionTimeout: 5000, baseURL: `http://localhost:${port}`, locale: 'en-US' },
  webServer: {
    // The real API serving the real build, on the test database and the free demo provider.
    command: `uv run alembic upgrade head && uv run uvicorn backend.api.app:create_app --factory --port ${port}`,
    cwd: root,
    url: `http://localhost:${port}/health/ready`,
    env: {
      APP_ENV: 'test',
      LOG_LEVEL: 'WARNING',
      DATABASE_URL:
        process.env.E2E_DATABASE_URL ?? 'postgresql://wanger:local-only@127.0.0.1:5432/wanger_e2e',
      // Not a secret: it protects invented test data only.
      DATA_ENCRYPTION_KEY: 'a2tra2tra2tra2tra2tra2tra2tra2tra2tra2tra2s=',
      SIGNUP_MODE: 'open',
      AI_PROVIDER: 'demo',
      WEB_DIST: 'apps/web/dist',
    },
  },
})
