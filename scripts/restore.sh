#!/usr/bin/env bash
# ============================================================================
# Kanzen — restauração de PostgreSQL + volume de anexos.
# ----------------------------------------------------------------------------
# Uso:
#   scripts/restore.sh [BACKUP_DIR] --yes [--skip-pre-backup]
#
# Sem BACKUP_DIR, usa o backup mais recente em $BACKUP_DIR/backups.
# O script:
#   1. valida checksums;
#   2. (opcional) gera um backup de segurança do estado atual;
#   3. para backend/frontend;
#   4. recria o banco e restaura o dump;
#   5. substitui o conteúdo do volume de anexos;
#   6. sobe a aplicação, aguarda healthcheck e executa check-integrity.
#
# É uma operação destrutiva para o banco atual: exige confirmação explícita.
# ============================================================================
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT_DIR/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT_DIR/docker-compose.yml}"
BACKUP_HELPER_IMAGE="${BACKUP_HELPER_IMAGE:-python:3.12.16-slim-bookworm}"

BACKUP_DIR=""
ASSUME_YES=0
SKIP_PRE_BACKUP=0

usage() {
    sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --yes) ASSUME_YES=1; shift ;;
        --skip-pre-backup) SKIP_PRE_BACKUP=1; shift ;;
        -h|--help) usage; exit 0 ;;
        --*) echo "Parâmetro desconhecido: $1" >&2; usage >&2; exit 2 ;;
        *) BACKUP_DIR="$1"; shift ;;
    esac
done

if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    . "$ENV_FILE"
    set +a
fi

POSTGRES_USER="${POSTGRES_USER:-kanzen}"
POSTGRES_DB="${POSTGRES_DB:-kanzen}"
BACKUPS_ROOT="${BACKUPS_ROOT:-$ROOT_DIR/backups}"
COMPOSE=(docker compose -f "$COMPOSE_FILE")

if [[ -z "$BACKUP_DIR" ]]; then
    BACKUP_DIR="$(find "$BACKUPS_ROOT" -mindepth 1 -maxdepth 1 -type d \
        -name '20[0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z' \
        -print 2>/dev/null | sort | tail -n 1 || true)"
fi

if [[ -z "$BACKUP_DIR" || ! -d "$BACKUP_DIR" ]]; then
    echo "ERRO: diretório de backup não encontrado. Informe BACKUP_DIR." >&2
    exit 2
fi
BACKUP_DIR="$(cd "$BACKUP_DIR" && pwd)"

for required in database.dump attachments.tar.gz checksums.sha256; do
    if [[ ! -s "$BACKUP_DIR/$required" ]]; then
        echo "ERRO: arquivo ausente ou vazio: $BACKUP_DIR/$required" >&2
        exit 1
    fi
done

echo "[restore] Validando checksums..."
(cd "$BACKUP_DIR" && sha256sum -c checksums.sha256)

if [[ "$ASSUME_YES" -ne 1 ]]; then
    echo
    echo "ATENÇÃO: o banco '$POSTGRES_DB' será APAGADO e substituído pelo backup:"
    echo "  $BACKUP_DIR"
    read -r -p "Digite RESTAURAR para continuar: " confirmation
    if [[ "$confirmation" != "RESTAURAR" ]]; then
        echo "Operação cancelada." >&2
        exit 1
    fi
fi

if [[ "$SKIP_PRE_BACKUP" -ne 1 ]]; then
    echo "[restore] Gerando backup de segurança do estado atual..."
    PRE_DIR="$BACKUPS_ROOT/pre-restore-$(date -u +%Y%m%dT%H%M%SZ)"
    COMPOSE_FILE="$COMPOSE_FILE" ENV_FILE="$ENV_FILE" \
        "$ROOT_DIR/scripts/backup.sh" --consistent --output-dir "$PRE_DIR" \
        --retention-days 30
    echo "[restore] Backup de segurança: $PRE_DIR"
fi

echo "[restore] Parando backend/frontend..."
"${COMPOSE[@]}" stop backend frontend >/dev/null 2>&1 || true

# Garante que o container do backend exista para acessar o volume de anexos.
"${COMPOSE[@]}" create backend >/dev/null
BACKEND_ID="$("${COMPOSE[@]}" ps -aq backend)"
if [[ -z "$BACKEND_ID" ]]; then
    echo "ERRO: container backend não encontrado." >&2
    exit 1
fi

echo "[restore] Recriando o banco '$POSTGRES_DB'..."
"${COMPOSE[@]}" exec -T postgres psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 <<SQL
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname = '$POSTGRES_DB' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS "$POSTGRES_DB";
CREATE DATABASE "$POSTGRES_DB" OWNER "$POSTGRES_USER";
SQL

echo "[restore] Restaurando o dump..."
"${COMPOSE[@]}" exec -T postgres pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    --no-owner --no-privileges --exit-on-error --single-transaction \
    < "$BACKUP_DIR/database.dump"

echo "[restore] Restaurando anexos..."
docker run --rm --volumes-from "$BACKEND_ID" -v "$BACKUP_DIR:/backup:ro" "$BACKUP_HELPER_IMAGE" \
    sh -c 'mkdir -p /data/attachments && find /data/attachments -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar -xzf /backup/attachments.tar.gz -C /data/attachments'

# A imagem de produção roda como UID/GID 10001. Em desenvolvimento o processo
# roda como root, que continua conseguindo acessar os arquivos.
docker run --rm --volumes-from "$BACKEND_ID" "$BACKUP_HELPER_IMAGE" \
    sh -c "chown -R ${APP_UID:-10001}:${APP_GID:-10001} /data/attachments"

echo "[restore] Subindo a aplicação..."
"${COMPOSE[@]}" up -d

echo "[restore] Aguardando healthcheck do backend..."
BACKEND_ID="$("${COMPOSE[@]}" ps -q backend)"
for _ in $(seq 1 60); do
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$BACKEND_ID" 2>/dev/null || echo starting)"
    if [[ "$status" == "healthy" ]]; then break; fi
    if [[ "$status" == "unhealthy" || "$status" == "exited" ]]; then
        echo "ERRO: backend não ficou saudável (status=$status)." >&2
        exit 1
    fi
    sleep 2
done

if [[ "$status" != "healthy" ]]; then
    echo "ERRO: timeout aguardando o backend ficar saudável." >&2
    exit 1
fi

echo "[restore] Verificando integridade (banco + arquivos)..."
"${COMPOSE[@]}" exec -T backend python -m app.cli check-integrity

echo "[restore] Concluído. Backup restaurado de: $BACKUP_DIR"
