"""Testes de anexos e armazenamento (Fase 4)."""

import itertools
from pathlib import Path

import pytest
from conftest import VALID_CNPJS
from factories import PDF_BYTES, PNG_BYTES, create_ticket, get_events, make_client, upload_files
from sqlalchemy import func, select

from app.models.ticket_attachment import TicketAttachment
from app.services.storage_service import LocalStorage, StorageError, get_storage

_CLIENT_COUNTER = itertools.count()


def _ticket(client, headers):
    cnpj = VALID_CNPJS[next(_CLIENT_COUNTER) % len(VALID_CNPJS)]
    return create_ticket(client, headers, make_client(client, headers, cnpj=cnpj))


def test_upload_and_list_attachment(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)

    response = upload_files(client, headers, ticket["id"], [("foto.png", PNG_BYTES, "image/png")])
    body = response.json()
    assert len(body) == 1
    attachment = body[0]
    assert attachment["original_filename"] == "foto.png"
    assert attachment["mime_type"] == "image/png"
    assert attachment["file_extension"] == "png"
    assert attachment["file_size"] == len(PNG_BYTES)
    assert attachment["uploaded_by"]["email"] == "operator@kanzen.dev"
    assert attachment["category"] == "IMAGE"
    assert attachment["inline_viewable"] is True

    listing = client.get(f"/api/v1/tickets/{ticket['id']}/attachments", headers=headers)
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [attachment["id"]]


def test_upload_multiple_files(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    response = upload_files(
        client,
        headers,
        ticket["id"],
        [
            ("foto.png", PNG_BYTES, "image/png"),
            ("relatorio.pdf", PDF_BYTES, "application/pdf"),
            ("notas.txt", b"conteudo textual", "text/plain"),
        ],
    )
    assert len(response.json()) == 3
    listing = client.get(f"/api/v1/tickets/{ticket['id']}/attachments", headers=headers).json()
    assert {item["original_filename"] for item in listing} == {
        "foto.png",
        "relatorio.pdf",
        "notas.txt",
    }


def test_extension_mime_and_signature_validation(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)

    # Extensão não autorizada.
    upload_files(
        client,
        headers,
        ticket["id"],
        [("malware.exe", b"MZ", "application/x-msdownload")],
        expect=415,
    )
    # MIME declarado incompatível com a extensão.
    upload_files(client, headers, ticket["id"], [("foto.png", PNG_BYTES, "text/plain")], expect=415)
    # Conteúdo real não corresponde à extensão (magic bytes).
    upload_files(
        client, headers, ticket["id"], [("falso.pdf", b"nao e pdf", "application/pdf")], expect=415
    )
    # Arquivo vazio.
    upload_files(client, headers, ticket["id"], [("vazio.txt", b"", "text/plain")], expect=422)

    listing = client.get(f"/api/v1/tickets/{ticket['id']}/attachments", headers=headers).json()
    assert listing == []


def test_file_above_limit_is_rejected(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    oversized = b"a" * (1024 * 1024 + 1)
    upload_files(
        client, headers, ticket["id"], [("grande.txt", oversized, "text/plain")], expect=413
    )
    listing = client.get(f"/api/v1/tickets/{ticket['id']}/attachments", headers=headers).json()
    assert listing == []


def test_path_traversal_filename_is_rejected(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    upload_files(
        client,
        headers,
        ticket["id"],
        [("../../etc/passwd", b"root:x:0:0", "text/plain")],
        expect=422,
    )
    upload_files(
        client,
        headers,
        ticket["id"],
        [("..\\..\\windows\\win.ini", b"[fonts]", "text/plain")],
        expect=422,
    )


def test_same_filename_never_overwrites(client, operator_token, bearer, db_session):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    first = upload_files(
        client, headers, ticket["id"], [("arquivo.txt", b"primeiro", "text/plain")]
    ).json()[0]
    second = upload_files(
        client, headers, ticket["id"], [("arquivo.txt", b"segundo", "text/plain")]
    ).json()[0]
    assert first["id"] != second["id"]

    keys = list(
        db_session.scalars(
            select(TicketAttachment.storage_key).where(TicketAttachment.ticket_id == ticket["id"])
        ).all()
    )
    assert len(keys) == len(set(keys)) == 2
    storage = get_storage()
    assert storage.exists(first_key := keys[0]) and storage.exists(keys[1])
    assert first_key  # silencia linters de variável usada


def test_attachments_require_authentication(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    attachment = upload_files(
        client, headers, ticket["id"], [("a.txt", b"a", "text/plain")]
    ).json()[0]

    assert client.get(f"/api/v1/tickets/{ticket['id']}/attachments").status_code == 401
    assert (
        client.get(
            f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}/view"
        ).status_code
        == 401
    )
    assert (
        client.get(
            f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}/download"
        ).status_code
        == 401
    )


def test_attachment_must_belong_to_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    other_ticket = _ticket(client, headers)
    attachment = upload_files(
        client, headers, ticket["id"], [("a.txt", b"a", "text/plain")]
    ).json()[0]

    assert (
        client.get(
            f"/api/v1/tickets/{other_ticket['id']}/attachments/{attachment['id']}",
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/tickets/{other_ticket['id']}/attachments/{attachment['id']}/download",
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/tickets/{other_ticket['id']}/attachments/{attachment['id']}",
            headers=headers,
        ).status_code
        == 404
    )


def test_view_and_download_headers(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    image = upload_files(
        client, headers, ticket["id"], [("foto.png", PNG_BYTES, "image/png")]
    ).json()[0]
    pdf = upload_files(
        client, headers, ticket["id"], [("doc.pdf", PDF_BYTES, "application/pdf")]
    ).json()[0]

    view = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{image['id']}/view",
        headers=headers,
    )
    assert view.status_code == 200
    assert view.content == PNG_BYTES
    assert view.headers["content-type"].startswith("image/png")
    assert view.headers["content-disposition"].startswith("inline")
    assert view.headers["x-content-type-options"] == "nosniff"

    pdf_view = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{pdf['id']}/view",
        headers=headers,
    )
    assert pdf_view.headers["content-disposition"].startswith("inline")
    assert pdf_view.headers["content-type"].startswith("application/pdf")

    download = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{pdf['id']}/download",
        headers=headers,
    )
    assert download.status_code == 200
    assert download.content == PDF_BYTES
    assert download.headers["content-disposition"].startswith("attachment")


def test_audio_and_video_are_viewable(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32
    mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 20
    video = upload_files(client, headers, ticket["id"], [("clipe.mp4", mp4, "video/mp4")]).json()[0]
    audio = upload_files(client, headers, ticket["id"], [("audio.mp3", mp3, "audio/mpeg")]).json()[
        0
    ]
    assert video["category"] == "VIDEO" and video["inline_viewable"] is True
    assert audio["category"] == "AUDIO" and audio["inline_viewable"] is True

    video_response = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{video['id']}/view",
        headers=headers,
    )
    assert video_response.status_code == 200
    assert video_response.headers["content-type"].startswith("video/mp4")
    assert video_response.headers["content-disposition"].startswith("inline")

    audio_response = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{audio['id']}/view",
        headers=headers,
    )
    assert audio_response.status_code == 200
    assert audio_response.headers["content-type"].startswith("audio/mpeg")
    assert audio_response.headers["content-disposition"].startswith("inline")


def test_active_content_is_forced_to_download(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    attachment = upload_files(
        client, headers, ticket["id"], [("icone.svg", svg, "image/svg+xml")]
    ).json()[0]
    response = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}/view",
        headers=headers,
    )
    assert response.headers["content-disposition"].startswith("attachment")
    assert response.headers["content-type"].startswith("application/octet-stream")
    assert response.headers["content-security-policy"].startswith("default-src 'none'")


def test_range_request(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    content = b"0123456789" * 10
    attachment = upload_files(
        client, headers, ticket["id"], [("dados.txt", content, "text/plain")]
    ).json()[0]

    response = client.get(
        f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}/download",
        headers={**headers, "Range": "bytes=10-19"},
    )
    assert response.status_code == 206
    assert response.content == content[10:20]
    assert response.headers["content-range"] == f"bytes 10-19/{len(content)}"


def test_delete_attachment_soft_and_preserves_file(client, operator_token, bearer, db_session):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    attachment = upload_files(
        client, headers, ticket["id"], [("a.txt", b"conteudo", "text/plain")]
    ).json()[0]
    row = db_session.get(TicketAttachment, attachment["id"])
    key = row.storage_key
    storage = get_storage()
    assert storage.exists(key)

    response = client.delete(
        f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}",
        headers=headers,
    )
    assert response.status_code == 204

    listing = client.get(f"/api/v1/tickets/{ticket['id']}/attachments", headers=headers).json()
    assert listing == []
    assert (
        client.get(
            f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}",
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}",
            headers=headers,
        ).status_code
        == 409
    )
    # Exclusão lógica: arquivo físico continua no armazenamento.
    assert storage.exists(key)


def test_upload_and_delete_are_audited(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    attachment = upload_files(
        client, headers, ticket["id"], [("a.txt", b"a", "text/plain")]
    ).json()[0]
    client.delete(
        f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}",
        headers=headers,
    )
    events = get_events(client, headers, ticket["id"])
    uploaded = [e for e in events if e["event_type"] == "TICKET_ATTACHMENT_UPLOADED"]
    deleted = [e for e in events if e["event_type"] == "TICKET_ATTACHMENT_DELETED"]
    assert len(uploaded) == 1 and len(deleted) == 1
    assert uploaded[0]["new_values"]["attachment_id"] == attachment["id"]
    assert deleted[0]["old_values"]["attachment_id"] == attachment["id"]


def test_failure_between_filesystem_and_database_compensates(
    client, operator_token, bearer, db_session, monkeypatch
):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)

    def _fail(self, source_path: Path, key: str) -> None:
        raise OSError("falha simulada de disco")

    monkeypatch.setattr(LocalStorage, "save_path", _fail)
    with pytest.raises(OSError):
        client.post(
            f"/api/v1/tickets/{ticket['id']}/attachments",
            files=[("files", ("a.txt", b"a", "text/plain"))],
            headers=headers,
        )

    count = db_session.scalar(
        select(func.count())
        .select_from(TicketAttachment)
        .where(TicketAttachment.ticket_id == ticket["id"])
    )
    assert count == 0


def test_invalid_file_in_batch_creates_no_rows(client, operator_token, bearer, db_session):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    upload_files(
        client,
        headers,
        ticket["id"],
        [
            ("ok.txt", b"ok", "text/plain"),
            ("ruim.exe", b"MZ", "application/x-msdownload"),
        ],
        expect=415,
    )
    count = db_session.scalar(
        select(func.count())
        .select_from(TicketAttachment)
        .where(TicketAttachment.ticket_id == ticket["id"])
    )
    assert count == 0


def test_retention_purges_physical_file_after_soft_delete(
    client, operator_token, bearer, db_session
):
    from datetime import UTC, datetime, timedelta

    from app.services.attachment_service import purge_attachment_files

    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    attachment = upload_files(
        client, headers, ticket["id"], [("a.txt", b"conteudo", "text/plain")]
    ).json()[0]
    client.delete(f"/api/v1/tickets/{ticket['id']}/attachments/{attachment['id']}", headers=headers)

    row = db_session.get(TicketAttachment, attachment["id"])
    key = row.storage_key
    storage = get_storage()
    assert storage.exists(key)
    row.deleted_at = datetime.now(UTC) - timedelta(days=60)
    db_session.commit()

    removed = purge_attachment_files(db_session, retention_days=30)
    assert removed == 1
    assert not storage.exists(key)
    db_session.refresh(row)
    assert row.file_removed_at is not None


def test_storage_rejects_path_traversal_keys(tmp_path):
    storage = LocalStorage(tmp_path)
    with pytest.raises(StorageError):
        storage.open("../fora.txt")
    with pytest.raises(StorageError):
        storage.exists("/etc/passwd")
