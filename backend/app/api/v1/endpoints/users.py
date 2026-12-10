"""Endpoints de gerenciamento de usuários (escrita restrita a administradores)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination, require_admin
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.common import Page, PaginationParams
from app.schemas.user import UserCreate, UserRead, UserStatusUpdate, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserRead])
def list_users(
    pagination: PaginationParams = Depends(get_pagination),
    search: str | None = Query(default=None, min_length=1, max_length=255),
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    sort: str = Query(default="name", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[UserRead]:
    """Lista usuários (autenticados) com pesquisa, filtros, ordenação e paginação."""
    return user_service.list_users(
        db,
        page=pagination.page,
        limit=pagination.limit,
        search=search,
        role=role,
        is_active=is_active,
        sort=sort,
    )


@router.get("/{user_id}", response_model=UserRead)
def get_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> User:
    """Consulta um usuário pelo identificador."""
    return user_service.get_user(db, user_id)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> User:
    """Cria um usuário (somente administradores)."""
    return user_service.create_user(db, payload)


@router.put("/{user_id}", response_model=UserRead)
def update_user(
    user_id: UUID,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> User:
    """Atualiza um usuário (somente administradores)."""
    return user_service.update_user(db, user_id, payload)


@router.patch("/{user_id}/status", response_model=UserRead)
def update_user_status(
    user_id: UUID,
    payload: UserStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> User:
    """Ativa/desativa um usuário (somente administradores)."""
    return user_service.set_user_status(db, user_id, payload.is_active)
