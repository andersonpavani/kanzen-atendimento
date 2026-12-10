"""Schemas de anexos de atendimentos (Fase 4)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.refs import UserRef


class AttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    original_filename: str
    mime_type: str
    file_extension: str
    file_size: int
    category: str
    inline_viewable: bool
    uploaded_by: UserRef
    created_at: datetime
    deleted_at: datetime | None
    deleted_by: UserRef | None


__all__ = ["AttachmentRead"]
