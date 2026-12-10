"""Serviços de cadastro de clientes."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.client import Client
from app.schemas.client import ClientCreate, ClientRead, ClientUpdate
from app.schemas.common import Page, paginate

SORTABLE_COLUMNS = {
    "legal_name": Client.legal_name,
    "trade_name": Client.trade_name,
    "cnpj": Client.cnpj,
    "created_at": Client.created_at,
}


def _ilike(column: object, term: str) -> object:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")  # type: ignore[attr-defined]


def get_client(db: Session, client_id: UUID) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise NotFoundError("Cliente não encontrado.")
    return client


def list_clients(
    db: Session,
    *,
    page: int,
    limit: int,
    search: str | None = None,
    is_active: bool | None = None,
    sort: str = "created_at",
) -> Page[ClientRead]:
    """Lista clientes com pesquisa (razão social/nome fantasia/CNPJ), filtros e paginação."""
    stmt = select(Client)
    if search:
        conditions = [
            _ilike(Client.legal_name, search),
            _ilike(Client.trade_name, search),
        ]
        digits = "".join(ch for ch in search if ch.isdigit())
        if digits:
            conditions.append(Client.cnpj.like(f"%{digits}%"))
        stmt = stmt.where(or_(*conditions))
    if is_active is not None:
        stmt = stmt.where(Client.is_active.is_(is_active))

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)

    descending = sort.startswith("-")
    column_name = sort[1:] if descending else sort
    column = SORTABLE_COLUMNS.get(column_name, Client.created_at)
    stmt = stmt.order_by(column.desc() if descending else column.asc(), Client.id.asc())
    stmt = stmt.offset((page - 1) * limit).limit(limit)

    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)


def _ensure_cnpj_available(db: Session, cnpj: str, *, exclude_id: UUID | None = None) -> None:
    stmt = select(Client).where(Client.cnpj == cnpj)
    if exclude_id is not None:
        stmt = stmt.where(Client.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise ConflictError("Já existe um cliente com este CNPJ.")


def create_client(db: Session, payload: ClientCreate) -> Client:
    """Cria um cliente. CNPJ duplicado → 409 (também protegido pelo UNIQUE no banco)."""
    _ensure_cnpj_available(db, payload.cnpj)
    client = Client(
        legal_name=payload.legal_name,
        trade_name=payload.trade_name,
        cnpj=payload.cnpj,
        is_active=True,
    )
    db.add(client)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Já existe um cliente com este CNPJ.") from exc
    db.refresh(client)
    return client


def update_client(db: Session, client_id: UUID, payload: ClientUpdate) -> Client:
    """Atualiza um cliente (PUT)."""
    client = get_client(db, client_id)
    _ensure_cnpj_available(db, payload.cnpj, exclude_id=client.id)

    client.legal_name = payload.legal_name
    client.trade_name = payload.trade_name
    client.cnpj = payload.cnpj
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Já existe um cliente com este CNPJ.") from exc
    db.refresh(client)
    return client


def set_client_status(db: Session, client_id: UUID, is_active: bool) -> Client:
    """Ativa/desativa um cliente (exclusão física não é permitida)."""
    client = get_client(db, client_id)
    client.is_active = is_active
    db.commit()
    db.refresh(client)
    return client
