"""Referências enxutas reutilizadas pelos schemas (evitam dados internos)."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.sprint import SprintStatus


class UserRef(BaseModel):
    """Referência enxuta de usuário."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str


class ClientRef(BaseModel):
    """Referência enxuta de cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    legal_name: str
    trade_name: str | None
    cnpj: str


class SprintRef(BaseModel):
    """Referência enxuta de Sprint."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    status: SprintStatus
