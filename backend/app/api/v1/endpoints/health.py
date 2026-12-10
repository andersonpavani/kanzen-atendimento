"""Health checks da aplicação."""

import os

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.db.session import get_db
from app.services.storage_service import StorageError, get_storage

router = APIRouter(tags=["health"])


def _check_database(db: Session) -> None:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise ServiceUnavailableError("Banco de dados indisponível.") from exc


def _check_storage() -> None:
    try:
        storage = get_storage()
        root = getattr(storage, "root", None)
        if root is None or not os.path.isdir(root) or not os.access(root, os.W_OK):
            raise ServiceUnavailableError("Armazenamento de anexos indisponível.")
    except (StorageError, OSError) as exc:  # pragma: no cover - configuração inválida
        raise ServiceUnavailableError("Armazenamento de anexos indisponível.") from exc


@router.get("/health/live")
def health_live() -> dict[str, str]:
    """Liveness: o processo da aplicação está respondendo."""
    return {"status": "ok"}


@router.get("/health/ready")
def health_ready(db: Session = Depends(get_db)) -> dict[str, str]:
    """Readiness: banco de dados e armazenamento de anexos disponíveis."""
    _check_database(db)
    _check_storage()
    return {"status": "ok", "database": "up", "storage": "up"}


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verifica a aplicação, o PostgreSQL e o volume de anexos.

    Não expõe URLs, hosts, credenciais ou caminhos físicos.
    """
    _check_database(db)
    _check_storage()
    return {
        "status": "ok",
        "database": "up",
        "storage": "up",
        "version": get_settings().app_version,
    }
