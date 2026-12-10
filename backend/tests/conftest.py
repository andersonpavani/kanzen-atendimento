"""Fixtures dos testes — Fase 1.

Banco de testes ISOLADO (`kanzen_test`): criado automaticamente e com schema
gerenciado exclusivamente pelas migrations do Alembic. Os testes nunca tocam o
banco de desenvolvimento nem o de produção.

IMPORTANTE: as variáveis de ambiente abaixo são definidas ANTES de qualquer
importação de `app`, garantindo que a aplicação aponte para o banco de testes.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import tempfile

# ---------------------------------------------------------------------------
# 1) Configuração de ambiente (antes de importar `app`).
# ---------------------------------------------------------------------------

_BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1]
_ROOT_DIR = _BACKEND_DIR.parent

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT_DIR / ".env")
except ImportError:  # pragma: no cover
    pass

TEST_DATABASE_NAME = "kanzen_test"

ADMIN_EMAIL = "admin@kanzen.dev"
ADMIN_PASSWORD = "Admin12345!"
OPERATOR_EMAIL = "operator@kanzen.dev"
OPERATOR_PASSWORD = "Oper12345!"
OTHER_OPERATOR_EMAIL = "operator2@kanzen.dev"
OTHER_OPERATOR_PASSWORD = "Oper23456!"

# CNPJs válidos (dígitos verificadores conferidos) e inválidos para os testes.
VALID_CNPJS = [
    "11222333000181",
    "04252011000110",
    "52145409000108",
    "31768942000148",
    "18453276000190",
    "60746948000112",
    "27364531000110",
    "45997418000153",
]
INVALID_CNPJS = [
    "11111111111111",  # dígitos repetidos
    "11222333000182",  # dígito verificador incorreto
    "12345678000100",  # dígito verificador incorreto
    "123",  # tamanho inválido
]


def _to_test_database_url(url: str) -> str:
    """Troca o nome do banco pela base de testes, preservando o restante da URL."""
    base, sep, query = url.partition("?")
    head, _, _ = base.rpartition("/")
    test_url = f"{head}/{TEST_DATABASE_NAME}"
    return f"{test_url}{sep}{query}" if sep else test_url


_default_url = "postgresql+psycopg://kanzen:kanzen@localhost:5432/kanzen"
os.environ["DATABASE_URL"] = _to_test_database_url(os.environ.get("DATABASE_URL", _default_url))
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef0123456789abcdef")

# Armazenamento isolado dos testes (nunca toca o volume de desenvolvimento).
TEST_ATTACHMENTS_DIR = tempfile.mkdtemp(prefix="kanzen-test-attachments-")
os.environ.setdefault("ATTACHMENTS_DIR", TEST_ATTACHMENTS_DIR)
os.environ.setdefault("ATTACHMENTS_MAX_SIZE_BYTES", str(1024 * 1024))

# ---------------------------------------------------------------------------
# 2) Imports que dependem da configuração acima.
# ---------------------------------------------------------------------------

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic import command as alembic_command  # noqa: E402
from alembic.config import Config as AlembicConfig  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import reset_login_rate_limits  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import User, UserRole  # noqa: E402


def _server_admin_url(db_url: str) -> str:
    """URL para conectar ao banco `postgres` usando o driver psycopg puro."""
    without_driver = db_url.replace("postgresql+psycopg://", "postgresql://")
    head, _, _ = without_driver.rpartition("/")
    return f"{head}/postgres"


@pytest.fixture(scope="session")
def test_database():
    """Cria o banco de testes (se necessário) e aplica as migrations."""
    settings = get_settings()
    with psycopg.connect(_server_admin_url(settings.database_url), autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DATABASE_NAME,)
        ).fetchone()
        if not exists:
            conn.execute(f"CREATE DATABASE {TEST_DATABASE_NAME}")

    alembic_cfg = AlembicConfig(str(_BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_DIR / "migrations"))
    alembic_command.upgrade(alembic_cfg, "head")
    yield settings.database_url


@pytest.fixture(autouse=True)
def _clean_database(test_database):
    """Limpa as tabelas e arquivos após cada teste (banco de testes isolado)."""
    reset_login_rate_limits()
    yield
    reset_login_rate_limits()
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE notifications, ticket_attachments, ticket_comments, "
                "sprint_events, ticket_completions, ticket_events, "
                "ticket_relations, tickets, ticket_sequences, sprints, "
                "refresh_tokens, users, clients RESTART IDENTITY CASCADE"
            )
        )
    root = pathlib.Path(TEST_ATTACHMENTS_DIR)
    if root.exists():
        for child in root.iterdir():
            if child.name == ".staging":
                # Mantém o diretório (o backend o reutiliza); remove só sobras.
                for leftover in child.iterdir():
                    if leftover.is_dir():
                        shutil.rmtree(leftover, ignore_errors=True)
                    else:
                        leftover.unlink(missing_ok=True)
                continue
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)


@pytest.fixture
def db_session(test_database):
    """Sessão direta para preparar dados nos testes."""
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    """Cliente HTTP de teste apontando para a aplicação."""
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_user(db_session) -> User:
    user = User(
        name="Administrador Teste",
        email=ADMIN_EMAIL,
        password_hash=hash_password(ADMIN_PASSWORD),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def operator_user(db_session) -> User:
    user = User(
        name="Operador Teste",
        email=OPERATOR_EMAIL,
        password_hash=hash_password(OPERATOR_PASSWORD),
        role=UserRole.OPERATOR,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def other_operator_user(db_session) -> User:
    user = User(
        name="Segundo Operador",
        email=OTHER_OPERATOR_EMAIL,
        password_hash=hash_password(OTHER_OPERATOR_PASSWORD),
        role=UserRole.OPERATOR,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def login(client):
    """Realiza login via API e devolve o access token."""

    def _login(email: str, password: str) -> str:
        response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return response.json()["access_token"]

    return _login


@pytest.fixture
def bearer():
    """Gera o cabeçalho de autorização."""

    def _bearer(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    return _bearer


@pytest.fixture
def admin_token(admin_user, login) -> str:
    return login(ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture
def operator_token(operator_user, login) -> str:
    return login(OPERATOR_EMAIL, OPERATOR_PASSWORD)


@pytest.fixture
def other_operator_token(other_operator_user, login) -> str:
    return login(OTHER_OPERATOR_EMAIL, OTHER_OPERATOR_PASSWORD)
