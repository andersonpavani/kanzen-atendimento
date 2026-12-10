"""Serviços de gerenciamento de usuários."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.realtime.hub import notification_hub
from app.schemas.common import Page, paginate
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.auth_service import revoke_user_sessions

SORTABLE_COLUMNS = {
    "name": User.name,
    "email": User.email,
    "created_at": User.created_at,
}


def _ilike(column: object, term: str) -> object:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")  # type: ignore[attr-defined]


def count_active_admins(db: Session, *, exclude_id: UUID | None = None) -> int:
    """Conta administradores ativos (opcionalmente excluindo um usuário)."""
    stmt = (
        select(func.count())
        .select_from(User)
        .where(
            User.role == UserRole.ADMIN,
            User.is_active.is_(True),
        )
    )
    if exclude_id is not None:
        stmt = stmt.where(User.id != exclude_id)
    return int(db.scalar(stmt) or 0)


def get_user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Usuário não encontrado.")
    return user


def list_users(
    db: Session,
    *,
    page: int,
    limit: int,
    search: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
    sort: str = "name",
) -> Page[UserRead]:
    """Lista usuários com pesquisa, filtros, ordenação e paginação."""
    stmt = select(User)
    if search:
        stmt = stmt.where(_ilike(User.name, search) | _ilike(User.email, search))
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)

    descending = sort.startswith("-")
    column_name = sort[1:] if descending else sort
    column = SORTABLE_COLUMNS.get(column_name, User.name)
    stmt = stmt.order_by(column.desc() if descending else column.asc(), User.id.asc())
    stmt = stmt.offset((page - 1) * limit).limit(limit)

    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)


def create_user(db: Session, payload: UserCreate) -> User:
    """Cria um usuário. E-mail duplicado → 409."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ConflictError("E-mail já cadastrado.")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("E-mail já cadastrado.") from exc
    db.refresh(user)
    return user


def update_user(db: Session, user_id: UUID, payload: UserUpdate) -> User:
    """Atualiza um usuário (PUT), protegendo o último administrador ativo."""
    user = get_user(db, user_id)

    if payload.email != user.email:
        duplicated = db.scalar(select(User).where(User.email == payload.email))
        if duplicated is not None:
            raise ConflictError("E-mail já cadastrado.")

    removing_last_admin = (
        user.role == UserRole.ADMIN
        and user.is_active
        and payload.role != UserRole.ADMIN
        and count_active_admins(db, exclude_id=user.id) == 0
    )
    if removing_last_admin:
        raise ConflictError("Não é possível remover o último administrador ativo.")

    user.name = payload.name
    user.email = payload.email
    user.role = payload.role
    if payload.password:
        user.password_hash = hash_password(payload.password)
        # Troca de senha encerra as sessões existentes (o usuário precisa
        # autenticar novamente com a nova credencial).
        revoke_user_sessions(db, user.id)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("E-mail já cadastrado.") from exc
    db.refresh(user)
    return user


def set_user_status(db: Session, user_id: UUID, is_active: bool) -> User:
    """Ativa/desativa um usuário, sem permitir desativar o último admin ativo."""
    user = get_user(db, user_id)

    deactivating_last_admin = (
        not is_active
        and user.is_active
        and user.role == UserRole.ADMIN
        and count_active_admins(db, exclude_id=user.id) == 0
    )
    if deactivating_last_admin:
        raise ConflictError("Não é possível desativar o último administrador ativo.")

    user.is_active = is_active
    if not is_active:
        # Encerra refresh tokens e conexões WebSocket abertas.
        revoke_user_sessions(db, user.id)
    db.commit()
    if not is_active:
        notification_hub.close_user_threadsafe(user.id, code=4403)
    db.refresh(user)
    return user
