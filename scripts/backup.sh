#!/usr/bin/env bash
# ============================================================================
# Kanzen — backup consistente de PostgreSQL + volume de anexos.
# ----------------------------------------------------------------------------
# Uso:
#   scripts/backup.sh [--consistent] [--output-dir DIR] [--retention-days N]
#
# --consistent  para backend/frontend durante a cópia (recomendado em produção
#               ou em janela de manutenção), garantindo que banco e anexos
#               correspondam ao mesmo instante.
#
# O script nunca contém senha: as variáveis vêm do .env/compose. Os arquivos
# são criados com permissões restritas, fora dos volumes originais.
# ============================================================================
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT_DIR/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT_DIR/docker-compose.yml}"
BACKUP_HELPER_IMAGE="${BACKUP_HELPER_IMAGE:-python:3.12.16-slim-bookworm}"

CONSISTENT=0
OUTPUT_DIR=""
RETENTION_DAYS=""

usage() {
    sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --consistent) CONSISTENT=1; shift ;;
        --output-dir) OUTPUT_DIR="${2:?Informe o diretório}"; shift 2 ;;
        --retention-days) RETENTION_DAYS="${2:?Informe os dias}"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Parâmetro desconhecido: $1" >&2; usage >&2; exit 2 ;;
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
BACKUP_DIR="${OUTPUT_DIR:-${BACKUP_DIR:-$ROOT_DIR/backups}}"
RETENTION_DAYS="${RETENTION_DAYS:-${BACKUP_RETENTION_DAYS:-30}}"

if ! [[ "$RETENTION_DAYS" =~ ^[0-9]+$ ]] || [[ "$RETENTION_DAYS" -lt 1 ]]; then
    echo "ERRO: retenção deve ser um inteiro >= 1 (dias)." >&2
    exit 2
fi

COMPOSE=(docker compose -f "$COMPOSE_FILE")
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
BACKUP_DIR="$(cd "$BACKUP_DIR" && pwd)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$BACKUP_DIR/$STAMP"
TMP="$BACKUP_DIR/.tmp-$STAMP-$$"
WAS_BACKEND=0
WAS_FRONTEND=0
SUCCESS=0

if [[ -e "$TARGET" ]]; then
    echo "ERRO: destino já existe: $TARGET" >&2
    exit 1
fi

mkdir -m 700 "$TMP"
umask 077

cleanup() {
    local status=$?
    rm -rf "$TMP"
    if [[ "$CONSISTENT" -eq 1 ]]; then
        [[ "$WAS_BACKEND" -eq 1 ]] && "${COMPOSE[@]}" start backend >/dev/null 2>&1 || true
        [[ "$WAS_FRONTEND" -eq 1 ]] && "${COMPOSE[@]}" start frontend >/dev/null 2>&1 || true
    fi
    if [[ "$SUCCESS" -eq 1 ]]; then
        exit 0
    fi
    exit "$status"
}
trap cleanup EXIT

if ! "${COMPOSE[@]}" ps --status running --services 2>/dev/null | grep -qx postgres; then
    echo "ERRO: serviço postgres não está em execução para o compose $COMPOSE_FILE" >&2
    exit 1
fi

if [[ "$CONSISTENT" -eq 1 ]]; then
    if "${COMPOSE[@]}" ps --status running --services | grep -qx backend; then WAS_BACKEND=1; fi
    if "${COMPOSE[@]}" ps --status running --services | grep -qx frontend; then WAS_FRONTEND=1; fi
    echo "[backup] Parando backend/frontend para cópia consistente..."
    "${COMPOSE[@]}" stop backend frontend >/dev/null
    CONSISTENCY="quiesced"
else
    echo "[backup] AVISO: backup a quente (banco e anexos podem não ser do mesmo instante)."
    CONSISTENCY="hot"
fi

echo "[backup] Gerando dump do PostgreSQL..."
"${COMPOSE[@]}" exec -T postgres \
    pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    --format=custom --compress=9 --no-owner --no-privileges \
    > "$TMP/database.dump"

if [[ ! -s "$TMP/database.dump" ]]; then
    echo "ERRO: dump do banco vazio." >&2
    exit 1
fi

echo "[backup] Arquivando anexos..."
BACKEND_ID="$("${COMPOSE[@]}" ps -aq backend || true)"
if [[ -z "$BACKEND_ID" ]]; then
    echo "ERRO: container backend não encontrado (necessário para acessar o volume de anexos)." >&2
    exit 1
fi
docker run --rm --volumes-from "$BACKEND_ID" -v "$TMP:/backup" \
    -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" "$BACKUP_HELPER_IMAGE" \
    sh -c 'tar -czf /backup/attachments.tar.gz --exclude=.staging -C /data/attachments . && chown -R "$HOST_UID:$HOST_GID" /backup'

DB_REVISION="$("${COMPOSE[@]}" exec -T postgres \
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc \
    "SELECT version_num FROM alembic_version LIMIT 1" 2>/dev/null | tr -d '[:space:]' || true)"

{
    echo "created_at_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "consistency=$CONSISTENCY"
    echo "database_revision=${DB_REVISION:-unknown}"
    echo "postgres_database=$POSTGRES_DB"
    echo "git_commit=$(git -C "$ROOT_DIR" rev-parse --verify --quiet HEAD 2>/dev/null || echo unknown)"
} > "$TMP/manifest.txt"

(
    cd "$TMP"
    sha256sum database.dump attachments.tar.gz > checksums.sha256
    du -h database.dump attachments.tar.gz > sizes.txt
)

mv "$TMP" "$TARGET"
chmod 700 "$TARGET"
chmod 600 "$TARGET"/*

echo "[backup] Concluído: $TARGET"
echo "[backup] Consistência: $CONSISTENCY"
cat "$TARGET/sizes.txt"

# Retenção: remove backups antigos somente após um backup bem-sucedido.
while IFS= read -r old; do
    [[ -z "$old" ]] && continue
    if [[ "$old" == "$TARGET" ]]; then continue; fi
    echo "[backup] Removendo backup antigo (retenção ${RETENTION_DAYS}d): $old"
    rm -rf "$old"
done < <(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d \
    -name '20[0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z' \
    -mtime +"$RETENTION_DAYS" -print)

SUCCESS=1
