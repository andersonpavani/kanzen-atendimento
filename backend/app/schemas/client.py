"""Schemas de clientes."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.cnpj import normalize_cnpj, validate_cnpj


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    legal_name: str
    trade_name: str | None
    cnpj: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ClientCreate(BaseModel):
    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: str | None = Field(default=None, max_length=255)
    cnpj: str

    @field_validator("legal_name")
    @classmethod
    def strip_legal_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Razão social é obrigatória.")
        return value

    @field_validator("trade_name")
    @classmethod
    def normalize_trade_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("cnpj")
    @classmethod
    def validate_cnpj_field(cls, value: str) -> str:
        digits = normalize_cnpj(value)
        if len(digits) != 14:
            raise ValueError("CNPJ deve conter 14 dígitos.")
        if not validate_cnpj(digits):
            raise ValueError("CNPJ inválido (dígitos verificadores).")
        return digits


class ClientStatusUpdate(BaseModel):
    is_active: bool


class ClientUpdate(BaseModel):
    """Atualização completa (PUT) de clientes."""

    legal_name: str = Field(min_length=2, max_length=255)
    trade_name: str | None = Field(default=None, max_length=255)
    cnpj: str

    @field_validator("legal_name")
    @classmethod
    def strip_legal_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Razão social é obrigatória.")
        return value

    @field_validator("trade_name")
    @classmethod
    def normalize_trade_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("cnpj")
    @classmethod
    def validate_cnpj_field(cls, value: str) -> str:
        digits = normalize_cnpj(value)
        if len(digits) != 14:
            raise ValueError("CNPJ deve conter 14 dígitos.")
        if not validate_cnpj(digits):
            raise ValueError("CNPJ inválido (dígitos verificadores).")
        return digits
