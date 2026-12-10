"""Schemas comuns: paginação padronizada."""

from pydantic import BaseModel, Field


class Page[T](BaseModel):
    """Página de resultados de uma listagem."""

    items: list[T]
    page: int
    limit: int
    total: int
    pages: int


class PaginationParams(BaseModel):
    """Parâmetros de paginação validados."""

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


def paginate[T](items: list[T], *, total: int, page: int, limit: int) -> Page[T]:
    pages = (total + limit - 1) // limit if limit else 0
    return Page(items=items, page=page, limit=limit, total=total, pages=pages)
