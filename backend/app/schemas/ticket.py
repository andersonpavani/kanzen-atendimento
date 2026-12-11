"""Schemas de atendimentos (entrada e saída)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.labels import TicketLabel
from app.models.ticket import TicketLocation, TicketStatus
from app.schemas.refs import ClientRef, SprintRef, UserRef
from app.utils.richtext import richtext_has_text, validate_richtext

__all__ = [
    "ClientRef",
    "RequesterSuggestions",
    "TicketCancel",
    "TicketComplete",
    "TicketCreate",
    "TicketMove",
    "TicketMoveToSprint",
    "TicketRead",
    "TicketReopen",
    "TicketSearchItem",
    "TicketSummary",
    "TicketTransferSprint",
    "TicketUpdate",
    "TicketQuickSearchResponse",
    "UserRef",
]


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: str
    sequence_year: int
    sequence_number: int
    client: ClientRef
    requester: str
    description: dict[str, Any]
    label: TicketLabel
    assignee: UserRef | None
    sprint: SprintRef | None
    location: TicketLocation
    status: TicketStatus
    board_position: float | None
    created_by: UserRef
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    completed_by: UserRef | None
    cancelled_at: datetime | None
    cancelled_by: UserRef | None
    cancellation_reason: str | None


class TicketSummary(BaseModel):
    """Resumo usado em listagens de relacionamentos e histórico do cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: str
    requester: str
    label: TicketLabel
    status: TicketStatus
    location: TicketLocation
    client: ClientRef
    assignee: UserRef | None
    created_at: datetime
    completed_at: datetime | None


class TicketSearchItem(BaseModel):
    """Item enxuto da pesquisa rápida global.

    Não inclui a descrição JSONB completa nem anexos — apenas os dados
    necessários para identificar o atendimento e um trecho da descrição.
    """

    id: UUID
    number: str
    client: ClientRef
    requester: str
    label: TicketLabel
    status: TicketStatus
    location: TicketLocation
    assignee: UserRef | None
    sprint: SprintRef | None
    description_snippet: str
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    cancelled_at: datetime | None


class TicketQuickSearchResponse(BaseModel):
    """Resultado limitado da pesquisa rápida e o total de correspondências."""

    items: list[TicketSearchItem]
    total: int


def _clean_text(value: str, field: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{field} é obrigatório.")
    return value


def _validate_description(value: Any) -> dict[str, Any]:
    doc = validate_richtext(value)
    if not richtext_has_text(doc):
        raise ValueError("A descrição é obrigatória.")
    return doc


class TicketCreate(BaseModel):
    """Criação de atendimento (o número é gerado exclusivamente pelo backend)."""

    client_id: UUID
    requester: str = Field(max_length=200)
    description: dict[str, Any]
    label: TicketLabel
    assignee_id: UUID | None = None

    @field_validator("requester")
    @classmethod
    def strip_requester(cls, value: str) -> str:
        return _clean_text(value, "O solicitante")

    @field_validator("description")
    @classmethod
    def check_description(cls, value: Any) -> dict[str, Any]:
        return _validate_description(value)


class TicketUpdate(TicketCreate):
    """Edição dos dados editáveis do atendimento.

    Não contém `number`, `location` nem `status`: esses campos não podem ser
    alterados por esta operação (o número é permanente; localização e situação
    têm operações próprias de ciclo de vida).
    """


class TicketCancel(BaseModel):
    """Cancelamento — justificativa obrigatória."""

    reason: str = Field(max_length=2000)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        return _clean_text(value, "A justificativa")


class RequesterSuggestions(BaseModel):
    """Sugestões de solicitantes já utilizados em atendimentos do cliente."""

    items: list[str]


# ---------------------------------------------------------------------------
# Fase 3 — movimentações (contratos específicos, sem edição livre de campos)
# ---------------------------------------------------------------------------


class TicketMoveToSprint(BaseModel):
    """Transferência do backlog para uma Sprint aberta."""

    sprint_id: UUID


class TicketTransferSprint(BaseModel):
    """Transferência entre duas Sprints (ambas abertas)."""

    target_sprint_id: UUID


class TicketMove(BaseModel):
    """Movimentação/reordenação de um card no Kanban.

    O cliente informa apenas a fila de destino e, opcionalmente, os vizinhos
    imediatos (`before_ticket_id`/`after_ticket_id`) para o cálculo da posição.
    `assignee_id` é usado pelo modal de responsável (A fazer → Em desenvolvimento)
    e é aplicado na mesma transação da movimentação.
    """

    target_status: TicketStatus
    before_ticket_id: UUID | None = None
    after_ticket_id: UUID | None = None
    assignee_id: UUID | None = None

    @model_validator(mode="after")
    def validate_status_and_neighbors(self) -> "TicketMove":
        from app.models.ticket import BOARD_STATUSES

        if self.target_status not in BOARD_STATUSES:
            raise ValueError("A fila de destino deve ser uma fila operacional do Kanban.")
        if self.before_ticket_id is not None and self.before_ticket_id == self.after_ticket_id:
            raise ValueError("Os vizinhos de posição devem ser diferentes.")
        return self


class TicketComplete(BaseModel):
    """Conclusão explícita (equivale a mover para a fila Concluídos)."""

    before_ticket_id: UUID | None = None
    after_ticket_id: UUID | None = None


class TicketReopen(BaseModel):
    """Reabertura de atendimento concluído (destino obrigatório)."""

    target: str
    sprint_id: UUID | None = None

    @model_validator(mode="after")
    def validate_target(self) -> "TicketReopen":
        if self.target not in {"BACKLOG", "SPRINT"}:
            raise ValueError("O destino da reabertura deve ser BACKLOG ou SPRINT.")
        if self.target == "SPRINT" and self.sprint_id is None:
            raise ValueError("Informe a Sprint de destino para reabrir em uma Sprint.")
        if self.target == "BACKLOG" and self.sprint_id is not None:
            raise ValueError("A reabertura para o backlog não aceita Sprint de destino.")
        return self
