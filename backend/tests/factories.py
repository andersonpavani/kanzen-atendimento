"""Fábricas de dados para os testes de atendimentos (Fase 2)."""

from __future__ import annotations

from conftest import VALID_CNPJS


def make_description(text: str = "Cliente relata falha na emissão de NFe.") -> dict:
    """Documento Tiptap mínimo e válido (formato armazenado em JSONB)."""
    return {
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": text}],
            }
        ],
    }


def make_client(client, headers: dict, **overrides) -> str:
    """Cadastra um cliente pela API e devolve o id (string)."""
    payload = {
        "legal_name": "Empresa Exemplo Ltda",
        "trade_name": "Empresa Exemplo",
        "cnpj": VALID_CNPJS[0],
    }
    payload.update(overrides)
    response = client.post("/api/v1/clients", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def ticket_payload(client_id, **overrides) -> dict:
    payload = {
        "client_id": client_id,
        "requester": "João da Silva",
        "description": make_description(),
        "label": "DUVIDA",
    }
    payload.update(overrides)
    return payload


def create_ticket(client, headers: dict, client_id, **overrides) -> dict:
    """Cria um atendimento pela API e devolve o corpo da resposta."""
    response = client.post(
        "/api/v1/tickets", json=ticket_payload(client_id, **overrides), headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def error_text(response) -> str:
    """Extrai o texto de erro de uma resposta (string ou lista de validação)."""
    detail = response.json().get("detail")
    if isinstance(detail, list):
        return "; ".join(str(item.get("msg", item)) for item in detail)
    return str(detail)


def make_sprint(client, headers: dict, **overrides) -> dict:
    """Cria uma Sprint pela API (headers devem ser de ADMIN)."""
    payload = {"name": "Sprint de Teste", "description": "Sprint criada em teste."}
    payload.update(overrides)
    response = client.post("/api/v1/sprints", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def add_to_sprint(client, headers: dict, ticket_id: str, sprint_id: str) -> dict:
    """Transfere um atendimento do backlog para uma Sprint."""
    response = client.post(
        f"/api/v1/tickets/{ticket_id}/move-to-sprint",
        json={"sprint_id": sprint_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def move_ticket(client, headers: dict, ticket_id: str, **payload) -> dict:
    response = client.post(f"/api/v1/tickets/{ticket_id}/move", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def get_board(client, headers: dict, sprint_id: str) -> dict:
    response = client.get(f"/api/v1/sprints/{sprint_id}/board", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def board_column(board: dict, status: str) -> list[dict]:
    return next(column["tickets"] for column in board["columns"] if column["status"] == status)


def get_events(client, headers: dict, ticket_id: str, **params) -> list[dict]:
    """Retorna todos os eventos do atendimento (varrendo as páginas)."""
    items: list[dict] = []
    page = 1
    while True:
        query = {"page": page, "limit": 100, **params}
        response = client.get(f"/api/v1/tickets/{ticket_id}/events", params=query, headers=headers)
        assert response.status_code == 200, response.text
        body = response.json()
        items.extend(body["items"])
        if page >= body["pages"]:
            return items
        page += 1


def upload_files(
    client,
    headers: dict,
    ticket_id: str,
    files: list[tuple[str, bytes, str]],
    *,
    expect: int = 201,
):
    """Envia um ou mais arquivos (multipart) para o atendimento."""
    multipart = [("files", (name, content, mime)) for name, content, mime in files]
    response = client.post(
        f"/api/v1/tickets/{ticket_id}/attachments", files=multipart, headers=headers
    )
    assert response.status_code == expect, response.text
    return response


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 32
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n"
