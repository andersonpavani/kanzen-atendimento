#!/usr/bin/env python3
"""Prepara o banco ISOLADO dos testes E2E (Fase 6).

- Recria o banco `*_e2e` (DROP/CREATE) — nunca toca no banco de desenvolvimento.
- Aplica todas as migrations Alembic.
- Cria um ADMIN e um OPERATOR fixos usados pelos testes.

Uso (a partir da raiz do repositório):

    .venv/bin/python scripts/e2e_prepare.py

Variáveis:
    E2E_DATABASE_URL  URL do banco de teste (obrigatório terminar em `_e2e`).
"""

from __future__ import annotations

import os
import pathlib
import shutil
import sys

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://kanzen:kanzen_dev_password_2026@localhost:15432/kanzen_e2e"
)
TEST_DATABASE_URL = os.environ.get("E2E_DATABASE_URL", DEFAULT_DATABASE_URL)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "e2e-secret-key-0123456789abcdef0123456789abcdef"
os.environ["ATTACHMENTS_DIR"] = "/tmp/kanzen-e2e-attachments"
os.environ["LOG_LEVEL"] = "WARNING"

ADMIN_EMAIL = "e2e.admin@kanzen.dev"
ADMIN_PASSWORD = "Admin12345!"
OPERATOR_EMAIL = "e2e.operator@kanzen.dev"
OPERATOR_PASSWORD = "Oper12345!"


def _connect_admin(database_name: str) -> None:
    import psycopg
    from sqlalchemy.engine import make_url

    url = make_url(TEST_DATABASE_URL)
    admin_url = url.set(drivername="postgresql", database=database_name)
    with psycopg.connect(
        admin_url.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        database = url.database
        assert database is not None
        connection.execute(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')
        connection.execute(f'CREATE DATABASE "{database}"')


def main() -> int:
    from sqlalchemy.engine import make_url

    database = make_url(TEST_DATABASE_URL).database or ""
    if not database.endswith("_e2e"):
        print(
            f"ERRO: o banco de E2E deve terminar com '_e2e' (recebido: {database!r}).",
            file=sys.stderr,
        )
        return 1

    print(f"Recriando banco isolado de E2E: {database}")
    _connect_admin("postgres")

    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(config, "head")

    from app.core.security import hash_password
    from app.db.session import SessionLocal
    from app.models.user import User, UserRole

    with SessionLocal() as db:
        db.add_all(
            [
                User(
                    name="Administrador E2E",
                    email=ADMIN_EMAIL,
                    password_hash=hash_password(ADMIN_PASSWORD),
                    role=UserRole.ADMIN,
                    is_active=True,
                ),
                User(
                    name="Operador E2E",
                    email=OPERATOR_EMAIL,
                    password_hash=hash_password(OPERATOR_PASSWORD),
                    role=UserRole.OPERATOR,
                    is_active=True,
                ),
            ]
        )
        db.commit()

    attachments = pathlib.Path("/tmp/kanzen-e2e-attachments")
    shutil.rmtree(attachments, ignore_errors=True)
    attachments.mkdir(parents=True, exist_ok=True)

    print(f"Banco pronto. Admin: {ADMIN_EMAIL} / Operador: {OPERATOR_EMAIL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
