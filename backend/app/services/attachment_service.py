"""Serviço de anexos dos atendimentos (Fase 4).

Fluxo de upload:
1. valida nome/extensão/MIME declarado;
2. grava o conteúdo em arquivo temporário no armazenamento, em blocos, sem
   carregar o arquivo inteiro em memória;
3. valida os magic bytes do tipo real;
4. promove o temporário para a chave física opaca e definitiva;
5. cria os metadados e a auditoria na mesma transação.

Como banco e filesystem não compartilham transação, qualquer falha após a
gravação provoca compensação (remoção dos arquivos salvos) antes de propagar o
erro. A exclusão é lógica; a limpeza física é feita por rotina de retenção.
"""

from __future__ import annotations

import logging
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.attachments import (
    accepted_upload_mimes,
    format_for_extension,
    normalize_mime,
    validate_signature,
)
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableError,
    UnsupportedMediaTypeError,
)
from app.models.ticket import TicketEventType
from app.models.ticket_attachment import TicketAttachment
from app.models.user import User
from app.schemas.attachment import AttachmentRead
from app.services import ticket_event_service, ticket_service
from app.services.storage_service import StorageError, generate_storage_key, get_storage

logger = logging.getLogger("kanzen.attachments")

CHUNK_SIZE = 1024 * 1024
HEADER_SIZE = 4096

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


@dataclass
class _PreparedUpload:
    original_filename: str
    extension: str
    mime_type: str
    file_size: int
    storage_key: str
    temp_path: Path


def sanitize_filename(raw_filename: str | None) -> tuple[str, str, object]:
    """Valida o nome original e resolve extensão/formato permitidos."""
    if not raw_filename:
        raise UnprocessableError("O nome do arquivo é obrigatório.")
    name = unicodedata.normalize("NFC", raw_filename).strip()
    if not name:
        raise UnprocessableError("O nome do arquivo é obrigatório.")
    # Caminhos fornecidos pelo usuário nunca são aceitos (path traversal).
    if "/" in name or "\\" in name or ".." in name:
        raise UnprocessableError("O nome do arquivo contém caminho não permitido.")
    name = _CONTROL_CHARS.sub("", name)
    if not name or name in {".", ".."}:
        raise UnprocessableError("O nome do arquivo é inválido.")
    if len(name) > 255:
        stem, dot, suffix = name.rpartition(".")
        name = f"{stem[: 254 - len(suffix)]}.{suffix}" if dot and len(suffix) <= 20 else name[:255]
    suffix = Path(name).suffix
    extension = suffix.lower().lstrip(".")
    if not extension:
        raise UnsupportedMediaTypeError("O arquivo deve possuir uma extensão autorizada.")
    if len(extension) > 20:
        raise UnsupportedMediaTypeError("A extensão do arquivo é inválida.")

    settings = get_settings()
    fmt = format_for_extension(extension, settings.attachments_extra_extensions_list)
    if fmt is None:
        raise UnsupportedMediaTypeError(f"Extensão .{extension} não permitida para anexos.")
    return name, extension, fmt


def _prepare_upload(upload: UploadFile, ticket_id: UUID, storage) -> _PreparedUpload:
    name, extension, fmt = sanitize_filename(upload.filename)
    declared_mime = normalize_mime(upload.content_type)
    if declared_mime not in accepted_upload_mimes(fmt):
        raise UnsupportedMediaTypeError(
            "O tipo MIME declarado não corresponde a uma extensão autorizada."
        )

    settings = get_settings()
    max_size = settings.attachments_max_size_bytes
    temp_path = storage.create_temp_path()
    size = 0
    head = bytearray()

    try:
        with temp_path.open("wb") as output:
            while chunk := upload.file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > max_size:
                    raise PayloadTooLargeError(f"O arquivo excede o limite de {max_size} bytes.")
                if len(head) < HEADER_SIZE:
                    head.extend(chunk[: HEADER_SIZE - len(head)])
                output.write(chunk)

        if size == 0:
            raise UnprocessableError("Não é permitido anexar arquivo vazio.")
        if not validate_signature(fmt, bytes(head)):
            raise UnsupportedMediaTypeError(
                "O conteúdo do arquivo não corresponde à extensão/MIME informados."
            )

        return _PreparedUpload(
            original_filename=name,
            extension=extension,
            mime_type=fmt.mime_type,
            file_size=size,
            storage_key=generate_storage_key(ticket_id, extension),
            temp_path=temp_path,
        )
    except Exception:
        storage.remove_temp(temp_path)
        raise


def upload_attachments(
    db: Session,
    ticket_id: UUID,
    uploads: list[UploadFile],
    user: User,
) -> list[TicketAttachment]:
    """Valida, armazena e registra múltiplos anexos com compensação de falhas."""
    settings = get_settings()
    if not uploads:
        raise UnprocessableError("Selecione ao menos um arquivo.")
    if len(uploads) > settings.attachments_max_files_per_request:
        raise UnprocessableError(
            f"Envie no máximo {settings.attachments_max_files_per_request} arquivos por vez."
        )

    ticket = ticket_service.get_ticket(db, ticket_id)
    storage = get_storage()
    prepared: list[_PreparedUpload] = []
    saved_keys: list[str] = []
    attachments: list[TicketAttachment] = []

    try:
        for upload in uploads:
            prepared.append(_prepare_upload(upload, ticket.id, storage))

        # Promove os temporários para as chaves definitivas somente após todos
        # os arquivos terem sido validados.
        for item in prepared:
            storage.save_path(item.temp_path, item.storage_key)
            item.temp_path = None  # type: ignore[assignment]
            saved_keys.append(item.storage_key)

        now = datetime.now(UTC)
        for item in prepared:
            attachment = TicketAttachment(
                id=uuid.uuid4(),
                ticket_id=ticket.id,
                original_filename=item.original_filename,
                storage_key=item.storage_key,
                mime_type=item.mime_type,
                file_extension=item.extension,
                file_size=item.file_size,
                uploaded_by_id=user.id,
                created_at=now,
            )
            attachment.uploaded_by = user
            db.add(attachment)
            attachments.append(attachment)

        db.flush()

        for attachment in attachments:
            ticket_event_service.record_event(
                db,
                ticket_id=ticket.id,
                event_type=TicketEventType.TICKET_ATTACHMENT_UPLOADED,
                user_id=user.id,
                new_values={
                    "attachment_id": str(attachment.id),
                    "original_filename": attachment.original_filename,
                    "mime_type": attachment.mime_type,
                    "file_extension": attachment.file_extension,
                    "file_size": attachment.file_size,
                    "uploaded_by_id": str(user.id),
                },
                metadata={
                    "attachment_id": str(attachment.id),
                    "original_filename": attachment.original_filename,
                },
            )
        db.commit()
    except Exception:
        db.rollback()
        # Compensação: remove arquivos já promovidos (o banco não os referencia).
        for key in saved_keys:
            try:
                storage.delete(key)
            except (StorageError, OSError):  # pragma: no cover - melhor esforço
                logger.warning("Falha ao remover arquivo órfão %s", key, exc_info=True)
        raise
    finally:
        for item in prepared:
            temp_path = getattr(item, "temp_path", None)
            if temp_path is not None:
                storage.remove_temp(temp_path)

    for attachment in attachments:
        db.refresh(attachment)
    return attachments


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------


def list_attachments(db: Session, ticket_id: UUID) -> list[AttachmentRead]:
    ticket_service.get_ticket(db, ticket_id)
    stmt = (
        select(TicketAttachment)
        .where(
            TicketAttachment.ticket_id == ticket_id,
            TicketAttachment.deleted_at.is_(None),
        )
        .order_by(TicketAttachment.created_at.desc(), TicketAttachment.id.desc())
    )
    return [AttachmentRead.model_validate(item) for item in db.scalars(stmt).all()]


def get_attachment(db: Session, ticket_id: UUID, attachment_id: UUID) -> TicketAttachment:
    """Busca ativa, garantindo a associação correta com o atendimento."""
    ticket_service.get_ticket(db, ticket_id)
    attachment = db.scalar(
        select(TicketAttachment).where(
            TicketAttachment.id == attachment_id,
            TicketAttachment.ticket_id == ticket_id,
        )
    )
    if attachment is None or attachment.deleted_at is not None:
        raise NotFoundError("Anexo não encontrado.")
    return attachment


def open_attachment(attachment: TicketAttachment):
    storage = get_storage()
    try:
        return storage.open(attachment.storage_key)
    except StorageError as exc:
        raise NotFoundError("Arquivo do anexo não encontrado no armazenamento.") from exc


# ---------------------------------------------------------------------------
# Exclusão lógica e retenção
# ---------------------------------------------------------------------------


def delete_attachment(
    db: Session,
    ticket_id: UUID,
    attachment_id: UUID,
    user: User,
) -> None:
    ticket_service.get_ticket(db, ticket_id)
    attachment = db.scalar(
        select(TicketAttachment)
        .where(
            TicketAttachment.id == attachment_id,
            TicketAttachment.ticket_id == ticket_id,
        )
        .with_for_update()
    )
    if attachment is None:
        raise NotFoundError("Anexo não encontrado.")
    if attachment.deleted_at is not None:
        raise ConflictError("Anexo já excluído.")

    now = datetime.now(UTC)
    attachment.deleted_at = now
    attachment.deleted_by_id = user.id

    ticket_event_service.record_event(
        db,
        ticket_id=ticket_id,
        event_type=TicketEventType.TICKET_ATTACHMENT_DELETED,
        user_id=user.id,
        old_values={
            "attachment_id": str(attachment.id),
            "original_filename": attachment.original_filename,
            "mime_type": attachment.mime_type,
            "file_extension": attachment.file_extension,
            "file_size": attachment.file_size,
            "uploaded_by_id": str(attachment.uploaded_by_id),
        },
        metadata={
            "attachment_id": str(attachment.id),
            "original_filename": attachment.original_filename,
            "deleted_at": now.isoformat(),
        },
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def purge_attachment_files(
    db: Session,
    *,
    retention_days: int | None = None,
    dry_run: bool = False,
) -> int:
    """Remove arquivos físicos de anexos excluídos após o período de retenção.

    O registro permanece no banco (auditoria). `file_removed_at` documenta a
    remoção física e impede nova tentativa.
    """
    settings = get_settings()
    days = settings.attachments_retention_days if retention_days is None else retention_days
    threshold = datetime.now(UTC) - timedelta(days=days)
    storage = get_storage()

    candidates = list(
        db.scalars(
            select(TicketAttachment).where(
                TicketAttachment.deleted_at.is_not(None),
                TicketAttachment.deleted_at < threshold,
                TicketAttachment.file_removed_at.is_(None),
            )
        ).all()
    )
    removed = 0
    for attachment in candidates:
        if dry_run:
            removed += 1
            continue
        try:
            storage.delete(attachment.storage_key)
        except (StorageError, OSError):
            logger.warning(
                "Falha ao remover arquivo físico do anexo %s", attachment.id, exc_info=True
            )
            continue
        attachment.file_removed_at = datetime.now(UTC)
        removed += 1
    if not dry_run and removed:
        db.commit()
    return removed


__all__ = [
    "delete_attachment",
    "get_attachment",
    "list_attachments",
    "open_attachment",
    "purge_attachment_files",
    "sanitize_filename",
    "upload_attachments",
]
