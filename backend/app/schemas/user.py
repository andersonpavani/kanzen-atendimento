"""Schemas de usuários."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


def _normalize_email(value: str) -> str:
    return value.strip().lower()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    # Única exigência de senha: tamanho mínimo (definido pelo usuário).
    password: str = Field(min_length=4, max_length=128)
    role: UserRole = UserRole.OPERATOR

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("O nome deve ter ao menos 2 caracteres.")
        return value


class UserUpdate(BaseModel):
    """Atualização completa (PUT). `password` opcional: altera apenas quando informada."""

    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    role: UserRole
    password: str | None = Field(default=None, min_length=4, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("O nome deve ter ao menos 2 caracteres.")
        return value


class UserStatusUpdate(BaseModel):
    is_active: bool
