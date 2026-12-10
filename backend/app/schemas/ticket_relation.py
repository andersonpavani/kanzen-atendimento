"""Schemas de relacionamentos entre atendimentos."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.ticket import TicketSummary, UserRef


class TicketRelationCreate(BaseModel):
    """Criação de vínculo a partir de um atendimento de origem."""

    target_ticket_id: UUID = Field(description="Atendimento de destino do vínculo.")


class RelatedTicketRead(BaseModel):
    """Atendimento relacionado, visto a partir do atendimento consultado."""

    relation_id: UUID
    relation_created_at: datetime
    relation_created_by: UserRef
    ticket: TicketSummary
