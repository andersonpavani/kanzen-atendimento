"""Schemas de notificações internas (Fase 4)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.notification import NotificationType


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    ticket_id: UUID | None
    type: NotificationType
    title: str
    message: str
    event_metadata: dict[str, Any] | None = Field(default=None, serialization_alias="metadata")
    created_at: datetime
    read_at: datetime | None
    is_read: bool


class UnreadCount(BaseModel):
    count: int


class MarkAllReadResult(BaseModel):
    updated: int


__all__ = ["MarkAllReadResult", "NotificationRead", "UnreadCount"]
