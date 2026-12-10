"""Contratos Pydantic (schemas de entrada e saída)."""

from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.client import ClientCreate, ClientRead, ClientUpdate
from app.schemas.common import Page, PaginationParams
from app.schemas.sprint import (
    BoardColumn,
    SprintBoard,
    SprintCreate,
    SprintEventRead,
    SprintRead,
    SprintUpdate,
)
from app.schemas.ticket import (
    ClientRef,
    TicketCancel,
    TicketComplete,
    TicketCreate,
    TicketMove,
    TicketMoveToSprint,
    TicketRead,
    TicketReopen,
    TicketSummary,
    TicketTransferSprint,
    TicketUpdate,
    UserRef,
)
from app.schemas.ticket_event import TicketEventRead
from app.schemas.ticket_relation import RelatedTicketRead, TicketRelationCreate
from app.schemas.user import UserCreate, UserRead, UserStatusUpdate, UserUpdate

__all__ = [
    "BoardColumn",
    "ClientCreate",
    "ClientRead",
    "ClientRef",
    "ClientUpdate",
    "LoginRequest",
    "Page",
    "PaginationParams",
    "RelatedTicketRead",
    "SprintBoard",
    "SprintCreate",
    "SprintEventRead",
    "SprintRead",
    "SprintUpdate",
    "TicketEventRead",
    "TicketCancel",
    "TicketComplete",
    "TicketCreate",
    "TicketMove",
    "TicketMoveToSprint",
    "TicketRead",
    "TicketReopen",
    "TicketRelationCreate",
    "TicketSummary",
    "TicketTransferSprint",
    "TicketUpdate",
    "TokenResponse",
    "UserCreate",
    "UserRead",
    "UserRef",
    "UserStatusUpdate",
    "UserUpdate",
]
