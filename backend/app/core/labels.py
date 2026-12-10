"""Etiquetas fixas dos atendimentos — fonte única de verdade no backend.

As sete etiquetas são definidas aqui (código, nome, cor e ícone). O frontend
espelha este catálogo em `frontend/src/lib/labels.ts`; nenhum usuário pode
cadastrar, excluir ou personalizar etiquetas.
"""

from dataclasses import dataclass
from enum import StrEnum


class TicketLabel(StrEnum):
    """Códigos de etiqueta aceitos pelo sistema (lista fechada)."""

    DUVIDA = "DUVIDA"
    CORRECAO = "CORRECAO"
    CORRECAO_URGENTE = "CORRECAO_URGENTE"
    CORRECAO_EMERGENCIAL = "CORRECAO_EMERGENCIAL"
    EVOLUCAO = "EVOLUCAO"
    EVOLUCAO_URGENTE = "EVOLUCAO_URGENTE"
    EVOLUCAO_EMERGENCIAL = "EVOLUCAO_EMERGENCIAL"


@dataclass(frozen=True, slots=True)
class LabelInfo:
    """Apresentação de uma etiqueta (mantida em sincronia com o frontend)."""

    code: TicketLabel
    name: str
    color: str  # cor em hexadecimal (referência visual)
    icon: str  # nome do ícone Lucide


LABELS: dict[TicketLabel, LabelInfo] = {
    TicketLabel.DUVIDA: LabelInfo(
        code=TicketLabel.DUVIDA, name="Dúvida", color="#2563EB", icon="circle-help"
    ),
    TicketLabel.CORRECAO: LabelInfo(
        code=TicketLabel.CORRECAO, name="Correção", color="#16A34A", icon="bug"
    ),
    TicketLabel.CORRECAO_URGENTE: LabelInfo(
        code=TicketLabel.CORRECAO_URGENTE,
        name="Correção urgente",
        color="#EA580C",
        icon="alert-triangle",
    ),
    TicketLabel.CORRECAO_EMERGENCIAL: LabelInfo(
        code=TicketLabel.CORRECAO_EMERGENCIAL,
        name="Correção emergencial",
        color="#DC2626",
        icon="siren",
    ),
    TicketLabel.EVOLUCAO: LabelInfo(
        code=TicketLabel.EVOLUCAO, name="Evolução", color="#9333EA", icon="lightbulb"
    ),
    TicketLabel.EVOLUCAO_URGENTE: LabelInfo(
        code=TicketLabel.EVOLUCAO_URGENTE, name="Evolução urgente", color="#EA580C", icon="zap"
    ),
    TicketLabel.EVOLUCAO_EMERGENCIAL: LabelInfo(
        code=TicketLabel.EVOLUCAO_EMERGENCIAL,
        name="Evolução emergencial",
        color="#DC2626",
        icon="flame",
    ),
}

# Valores para CHECK constraints e validações (ordem fixa/documentada).
LABEL_VALUES: tuple[str, ...] = tuple(label.value for label in TicketLabel)


def label_name(code: TicketLabel | str) -> str:
    """Retorna o nome exibível de uma etiqueta."""
    return LABELS[TicketLabel(code)].name
