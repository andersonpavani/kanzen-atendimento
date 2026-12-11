#!/usr/bin/env bash
# Executa os testes E2E em ambiente isolado (banco kanzen_e2e, portas 8001/5174).
#
# Uso:
#   scripts/e2e.sh                 # todos os testes
#   scripts/e2e.sh e2e/search.spec.ts
#   scripts/e2e.sh --headed
#
# Requisitos: PostgreSQL de desenvolvimento acessível (Docker Compose), .venv do
# backend e dependências npm instaladas no frontend (inclui @playwright/test).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export E2E_DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://${POSTGRES_USER:-kanzen}:${POSTGRES_PASSWORD:-kanzen}@localhost:15432/kanzen_e2e}"

"$ROOT_DIR/.venv/bin/python" "$ROOT_DIR/scripts/e2e_prepare.py"

cd "$ROOT_DIR/frontend"
exec npx playwright test "$@"
