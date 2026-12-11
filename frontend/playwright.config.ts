import { defineConfig, devices } from "@playwright/test";

/**
 * Testes E2E (Playwright) — Fase 6.
 *
 * Sobe um backend e um Vite DEDICADOS ao E2E (portas 8001/5174) apontando para
 * o banco isolado `kanzen_e2e`. O script `scripts/e2e.sh` recria esse banco e
 * aplica as migrations antes de iniciar os testes. Nunca use o banco de
 * desenvolvimento/produção: a URL é validada por `scripts/e2e_prepare.py`.
 */
const backendPort = Number(process.env.E2E_BACKEND_PORT ?? 8001);
const frontendPort = Number(process.env.E2E_FRONTEND_PORT ?? 5174);
const frontendUrl = `http://127.0.0.1:${frontendPort}`;
const databaseUrl =
  process.env.E2E_DATABASE_URL ??
  "postgresql+psycopg://kanzen:kanzen_dev_password_2026@localhost:15432/kanzen_e2e";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI
    ? [["list"], ["html", { open: "never" }]]
    : [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: frontendUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
    locale: "pt-BR",
    timezoneId: "America/Sao_Paulo",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: `cd ../backend && ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      url: `http://127.0.0.1:${backendPort}/api/v1/health/live`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        ...process.env,
        ENVIRONMENT: "test",
        DATABASE_URL: databaseUrl,
        SECRET_KEY: "e2e-secret-key-0123456789abcdef0123456789abcdef",
        SECURE_COOKIES: "false",
        DOCS_ENABLED: "false",
        CORS_ORIGINS: `${frontendUrl},http://localhost:${frontendPort}`,
        ATTACHMENTS_DIR: "/tmp/kanzen-e2e-attachments",
        LOG_LEVEL: "WARNING",
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort}`,
      url: frontendUrl,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        ...process.env,
        VITE_PROXY_TARGET: `http://127.0.0.1:${backendPort}`,
      },
    },
  ],
});
