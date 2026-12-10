"""Engine, factory de sessões e gerenciamento de transações."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _build_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


engine: Engine = _build_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Iterator[Session]:
    """Fornece uma sessão independente por requisição.

    Em caso de exceção a transação é revertida; o commit é explícito nos services.
    """
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@event.listens_for(Session, "after_commit")
def _publish_notifications_after_commit(session: Session) -> None:
    """Publica notificações somente depois do commit (fonte persistida)."""
    from app.services.notification_service import publish_pending

    publish_pending(session)


@event.listens_for(Session, "after_rollback")
def _discard_notifications_after_rollback(session: Session) -> None:
    from app.services.notification_service import discard_pending

    discard_pending(session)
