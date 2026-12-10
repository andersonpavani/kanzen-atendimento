"""Schemas de comentários de atendimentos (Fase 4)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.refs import UserRef

MAX_COMMENT_LENGTH = 10_000


def _clean_content(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("O comentário não pode estar vazio.")
    return value


class CommentCreate(BaseModel):
    content: str = Field(max_length=MAX_COMMENT_LENGTH)

    @field_validator("content")
    @classmethod
    def clean(cls, value: str) -> str:
        return _clean_content(value)


class CommentUpdate(CommentCreate):
    """Edição do próprio comentário (mesmas regras de conteúdo)."""


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    content: str
    user: UserRef
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    is_edited: bool


__all__ = ["CommentCreate", "CommentRead", "CommentUpdate", "MAX_COMMENT_LENGTH"]
