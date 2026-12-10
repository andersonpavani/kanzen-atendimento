#!/bin/sh
# Entrypoint do backend: aplica migrations e então executa o comando desejado.
set -e

# Em produção a imagem define APP_UID/APP_GID e o processo de aplicação roda
# sem privilégios. O diretório de anexos (volume) é preparado como root e
# entregue ao usuário da aplicação antes de reexecutar este entrypoint.
if [ -n "${APP_UID:-}" ] && [ "$(id -u)" = "0" ]; then
    ATTACHMENTS_DIR="${ATTACHMENTS_DIR:-/data/attachments}"
    mkdir -p "$ATTACHMENTS_DIR"
    chown "${APP_UID}:${APP_GID:-$APP_UID}" "$ATTACHMENTS_DIR"
    exec setpriv --reuid="$APP_UID" --regid="${APP_GID:-$APP_UID}" --clear-groups \
        "$0" "$@"
fi

echo "[entrypoint] Aplicando migrations (alembic upgrade head)..."
alembic upgrade head
echo "[entrypoint] Migrations em dia."

exec "$@"
