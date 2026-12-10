"""Serviços de relacionamentos entre atendimentos.

O relacionamento é **simétrico** (bidirecional): a linha guarda a direção em
que o vínculo foi criado, mas um índice único sobre
`(LEAST(source, target), GREATEST(source, target))` impede duplicidade nos dois
sentidos. Toda criação/remoção registra eventos nos **dois** atendimentos.
"""

from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.models.ticket import Ticket, TicketEventType
from app.models.ticket_relation import TicketRelation
from app.models.user import User
from app.schemas.ticket import TicketSummary
from app.schemas.ticket_relation import RelatedTicketRead, TicketRelationCreate
from app.services import ticket_event_service


def _load_tickets(db: Session, ticket_ids: set[UUID]) -> dict[UUID, Ticket]:
    if not ticket_ids:
        return {}
    stmt = select(Ticket).where(Ticket.id.in_(ticket_ids))
    return {ticket.id: ticket for ticket in db.scalars(stmt).all()}


def _related_read(relation: TicketRelation, ticket: Ticket) -> RelatedTicketRead:
    return RelatedTicketRead(
        relation_id=relation.id,
        relation_created_at=relation.created_at,
        relation_created_by=relation.created_by,
        ticket=TicketSummary.model_validate(ticket),
    )


def _other_id(relation: TicketRelation, ticket_id: UUID) -> UUID:
    return (
        relation.target_ticket_id
        if relation.source_ticket_id == ticket_id
        else relation.source_ticket_id
    )


def list_relations(db: Session, ticket_id: UUID) -> list[RelatedTicketRead]:
    """Lista os atendimentos relacionados (mais recentes primeiro)."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise NotFoundError("Atendimento não encontrado.")

    relations = list(
        db.scalars(
            select(TicketRelation)
            .where(
                or_(
                    TicketRelation.source_ticket_id == ticket_id,
                    TicketRelation.target_ticket_id == ticket_id,
                )
            )
            .order_by(TicketRelation.created_at.desc(), TicketRelation.id.asc())
        ).all()
    )
    if not relations:
        return []

    others = _load_tickets(db, {_other_id(relation, ticket_id) for relation in relations})
    return [
        _related_read(relation, others[_other_id(relation, ticket_id)])
        for relation in relations
        if _other_id(relation, ticket_id) in others
    ]


def create_relation(
    db: Session, ticket_id: UUID, payload: TicketRelationCreate, user: User
) -> RelatedTicketRead:
    """Vincula dois atendimentos (podem ser de clientes diferentes)."""
    source = db.get(Ticket, ticket_id)
    if source is None:
        raise NotFoundError("Atendimento não encontrado.")

    target_id = payload.target_ticket_id
    if target_id == source.id:
        raise UnprocessableError("Um atendimento não pode ser relacionado a ele mesmo.")

    target = db.get(Ticket, target_id)
    if target is None:
        raise NotFoundError("Atendimento a relacionar não encontrado.")

    existing = db.scalar(
        select(TicketRelation).where(
            or_(
                (TicketRelation.source_ticket_id == source.id)
                & (TicketRelation.target_ticket_id == target.id),
                (TicketRelation.source_ticket_id == target.id)
                & (TicketRelation.target_ticket_id == source.id),
            )
        )
    )
    if existing is not None:
        raise ConflictError("Atendimentos já relacionados.")

    relation = TicketRelation(
        source_ticket_id=source.id, target_ticket_id=target.id, created_by_id=user.id
    )
    db.add(relation)

    try:
        for origin, related in ((source, target), (target, source)):
            ticket_event_service.record_event(
                db,
                ticket_id=origin.id,
                event_type=TicketEventType.TICKET_RELATION_CREATED,
                user_id=user.id,
                metadata={
                    "related_ticket_id": str(related.id),
                    "related_ticket_number": related.number,
                },
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Atendimentos já relacionados.") from exc

    db.refresh(relation)
    return _related_read(relation, target)


def remove_relation(db: Session, ticket_id: UUID, relation_id: UUID, user: User) -> None:
    """Remove um vínculo (sem excluir nenhum dos atendimentos)."""
    relation = db.get(TicketRelation, relation_id)
    if relation is None or (
        relation.source_ticket_id != ticket_id and relation.target_ticket_id != ticket_id
    ):
        raise NotFoundError("Relacionamento não encontrado.")

    source_id = relation.source_ticket_id
    target_id = relation.target_ticket_id
    tickets = _load_tickets(db, {source_id, target_id})

    db.delete(relation)
    for origin_id, related_id in ((source_id, target_id), (target_id, source_id)):
        related = tickets.get(related_id)
        ticket_event_service.record_event(
            db,
            ticket_id=origin_id,
            event_type=TicketEventType.TICKET_RELATION_REMOVED,
            user_id=user.id,
            metadata={
                "related_ticket_id": str(related_id),
                "related_ticket_number": related.number if related else None,
            },
        )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível remover o relacionamento.") from exc
