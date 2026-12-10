"""Endpoints de anexos dos atendimentos (Fase 4).

O conteúdo dos arquivos nunca é servido por diretório público: todo acesso
passa por estas rotas autenticadas, com validação da associação
atendimento ↔ anexo.
"""

from __future__ import annotations

import unicodedata
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.attachments import ACTIVE_CONTENT_EXTENSIONS
from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.ticket_attachment import TicketAttachment
from app.models.user import User
from app.schemas.attachment import AttachmentRead
from app.services import attachment_service

router = APIRouter(tags=["attachments"])

STREAM_CHUNK = 1024 * 1024


def _content_disposition(disposition: str, filename: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode()
    ascii_name = (
        ascii_name.replace('"', "").replace("\\", "").replace("\r", "").replace("\n", "")
        or "arquivo"
    )
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def _safe_media_type(attachment: TicketAttachment) -> str:
    extension = attachment.file_extension.lower()
    if extension in ACTIVE_CONTENT_EXTENSIONS:
        # Nunca renderiza conteúdo ativo na origem principal da aplicação.
        return "application/octet-stream"
    if attachment.mime_type.startswith("text/") or attachment.mime_type in {
        "application/json",
        "application/xml",
        "application/sql",
        "application/yaml",
    }:
        return "text/plain; charset=utf-8"
    return attachment.mime_type


def _file_response(
    request: Request,
    attachment: TicketAttachment,
    *,
    disposition: str,
) -> Response:
    extension = attachment.file_extension.lower()
    if extension in ACTIVE_CONTENT_EXTENSIONS:
        disposition = "attachment"

    media_type = _safe_media_type(attachment)
    file_obj = attachment_service.open_attachment(attachment)
    size = attachment.file_size

    headers = {
        "Content-Disposition": _content_disposition(disposition, attachment.original_filename),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
        "Accept-Ranges": "bytes",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if extension in ACTIVE_CONTENT_EXTENSIONS:
        headers["Content-Security-Policy"] = "default-src 'none'; sandbox"

    start = 0
    end = size - 1
    status_code = status.HTTP_200_OK
    range_header = request.headers.get("range")
    if range_header and range_header.startswith("bytes=") and size > 0:
        try:
            raw_start, _, raw_end = range_header[6:].partition("-")
            if raw_start:
                start = int(raw_start)
                end = int(raw_end) if raw_end else size - 1
            elif raw_end:
                # Sufixo: últimos N bytes.
                suffix = int(raw_end)
                start = max(0, size - suffix)
                end = size - 1
            else:
                raise ValueError
            if start < 0 or end < start or start >= size:
                raise ValueError
            end = min(end, size - 1)
        except ValueError:
            file_obj.close()
            return Response(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                headers={"Content-Range": f"bytes */{size}"},
            )
        status_code = status.HTTP_206_PARTIAL_CONTENT
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    length = end - start + 1 if size > 0 else 0
    headers["Content-Length"] = str(length)

    def iterator():
        remaining = length
        try:
            file_obj.seek(start)
            while remaining > 0:
                chunk = file_obj.read(min(STREAM_CHUNK, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk
        finally:
            file_obj.close()

    return StreamingResponse(
        iterator(),
        status_code=status_code,
        media_type=media_type,
        headers=headers,
    )


@router.get("/tickets/{ticket_id}/attachments", response_model=list[AttachmentRead])
def list_attachments(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AttachmentRead]:
    """Lista os anexos ativos de um atendimento."""
    return attachment_service.list_attachments(db, ticket_id)


@router.post(
    "/tickets/{ticket_id}/attachments",
    response_model=list[AttachmentRead],
    status_code=status.HTTP_201_CREATED,
)
def upload_attachments(
    ticket_id: UUID,
    files: list[UploadFile] = File(..., description="Um ou mais arquivos."),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[TicketAttachment]:
    """Envia múltiplos anexos (streaming em blocos, validação e compensação)."""
    return attachment_service.upload_attachments(db, ticket_id, files, user)


@router.get(
    "/tickets/{ticket_id}/attachments/{attachment_id}",
    response_model=AttachmentRead,
)
def get_attachment(
    ticket_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TicketAttachment:
    """Metadados de um anexo do atendimento."""
    return attachment_service.get_attachment(db, ticket_id, attachment_id)


@router.get("/tickets/{ticket_id}/attachments/{attachment_id}/view")
def view_attachment(
    request: Request,
    ticket_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Response:
    """Visualiza o arquivo (inline apenas para formatos seguros)."""
    attachment = attachment_service.get_attachment(db, ticket_id, attachment_id)
    disposition = "inline" if attachment.inline_viewable else "attachment"
    return _file_response(request, attachment, disposition=disposition)


@router.get("/tickets/{ticket_id}/attachments/{attachment_id}/download")
def download_attachment(
    request: Request,
    ticket_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Response:
    """Baixa o arquivo com o nome original."""
    attachment = attachment_service.get_attachment(db, ticket_id, attachment_id)
    return _file_response(request, attachment, disposition="attachment")


@router.delete(
    "/tickets/{ticket_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_attachment(
    ticket_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Exclui logicamente o anexo (arquivo físico mantido pela retenção)."""
    attachment_service.delete_attachment(db, ticket_id, attachment_id, user)
