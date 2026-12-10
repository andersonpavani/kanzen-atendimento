"""Schemas de Sprints, quadro Kanban e auditoria de Sprint."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.sprint import SprintStatus
from app.models.ticket import TicketStatus
from app.schemas.refs import UserRef


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class SprintCreate(BaseModel):
    """Criação de Sprint (somente ADMIN)."""

    name: str = Field(max_length=150)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome da Sprint é obrigatório.")
        return value

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class SprintUpdate(BaseModel):
    """Edição de nome/descrição de Sprint aberta."""

    name: str = Field(max_length=150)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome da Sprint é obrigatório.")
        return value

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)


class SprintRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    status: SprintStatus
    created_by: UserRef
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None
    closed_by: UserRef | None
    tickets_count: int = 0
    completed_tickets_count: int = 0


class BoardColumn(BaseModel):
    """Uma das cinco filas fixas do quadro Kanban."""

    status: TicketStatus
    name: str
    tickets: list["TicketRead"]


class SprintBoard(BaseModel):
    """Quadro Kanban completo de uma Sprint."""

    sprint: SprintRead
    columns: list[BoardColumn]
    # Atendimentos que impedem o encerramento (não concluídos, inclusive cancelados).
    pending_tickets: list["TicketRead"]


class SprintEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sprint_id: UUID | None
    event_type: str
    user: UserRef
    created_at: datetime
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    event_metadata: dict[str, Any] | None = Field(default=None, serialization_alias="metadata")


from app.schemas.ticket import TicketRead  # noqa: E402  (evita import circular)

BoardColumn.model_rebuild()
SprintBoard.model_rebuild()
