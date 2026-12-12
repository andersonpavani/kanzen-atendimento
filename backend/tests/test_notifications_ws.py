"""Testes do WebSocket autenticado de notificações (Fase 4)."""

import itertools
import time

import pytest
from conftest import VALID_CNPJS
from factories import create_ticket, make_client
from starlette.websockets import WebSocketDisconnect

from app.realtime.hub import notification_hub

WS_PATH = "/api/v1/ws/notifications"

_CLIENT_COUNTER = itertools.count()


def _auth(ws, token: str) -> dict:
    ws.send_json({"type": "auth", "token": token})
    message = ws.receive_json()
    assert message["type"] == "auth_ok"
    return message


def _ticket(client, headers, **overrides):
    cnpj = VALID_CNPJS[next(_CLIENT_COUNTER) % len(VALID_CNPJS)]
    return create_ticket(client, headers, make_client(client, headers, cnpj=cnpj), **overrides)


def _assign(client, headers, ticket, assignee_id):
    payload = {
        "client_id": ticket["client"]["id"],
        "requester": ticket["requester"],
        "description": ticket["description"],
        "label": ticket["label"],
        "assignee_id": assignee_id,
    }
    response = client.put(f"/api/v1/tickets/{ticket['id']}", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response


def test_authenticated_connection_and_heartbeat(client, operator_token):
    with client.websocket_connect(WS_PATH) as ws:
        info = _auth(ws, operator_token)
        assert info["user_id"]
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_websocket_accepts_same_origin_not_listed_in_cors(client, operator_token):
    """Mesmo host do frontend é aceito mesmo se CORS_ORIGINS estiver incompleto."""
    with client.websocket_connect(WS_PATH, headers={"origin": "http://testserver"}) as ws:
        info = _auth(ws, operator_token)
        assert info["user_id"]


def test_websocket_rejects_foreign_origin(client):
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(WS_PATH, headers={"origin": "https://evil.example"}) as ws,
    ):
        ws.receive_json()


def test_connection_without_valid_auth_is_rejected(client):
    with client.websocket_connect(WS_PATH) as ws:
        ws.send_json({"type": "auth", "token": "token-invalido"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_connection_requires_auth_as_first_message(client, operator_token):
    with client.websocket_connect(WS_PATH) as ws:
        ws.send_json({"type": "ping"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_notification_is_delivered_to_correct_user(
    client, admin_token, operator_token, operator_user, bearer
):
    admin = bearer(admin_token)
    ticket = _ticket(client, admin)

    with client.websocket_connect(WS_PATH) as ws:
        _auth(ws, operator_token)
        _assign(client, admin, ticket, str(operator_user.id))
        message = ws.receive_json()

    assert message["type"] == "notification"
    notification = message["notification"]
    assert notification["type"] == "TICKET_ASSIGNED"
    assert notification["ticket_id"] == ticket["id"]
    assert "metadata" in notification


def test_multiple_connections_of_same_user_receive(
    client, admin_token, operator_token, operator_user, bearer
):
    admin = bearer(admin_token)
    ticket = _ticket(client, admin)

    with client.websocket_connect(WS_PATH) as first:
        _auth(first, operator_token)
        with client.websocket_connect(WS_PATH) as second:
            _auth(second, operator_token)
            _assign(client, admin, ticket, str(operator_user.id))
            first_message = first.receive_json()
            second_message = second.receive_json()

    assert first_message["notification"]["ticket_id"] == ticket["id"]
    assert second_message["notification"]["ticket_id"] == ticket["id"]


def test_notification_is_not_delivered_to_other_user(
    client,
    admin_token,
    operator_token,
    other_operator_token,
    operator_user,
    other_operator_user,
    bearer,
):
    admin = bearer(admin_token)
    ticket_for_other = _ticket(client, admin)
    ticket_for_operator = _ticket(client, admin)

    with client.websocket_connect(WS_PATH) as ws:
        _auth(ws, operator_token)
        # Notificação destinada a outro usuário: não deve chegar nesta conexão.
        _assign(client, admin, ticket_for_other, str(other_operator_user.id))
        # Em seguida, uma notificação destinada ao usuário da conexão.
        _assign(client, admin, ticket_for_operator, str(operator_user.id))
        message = ws.receive_json()

    assert message["notification"]["ticket_id"] == ticket_for_operator["id"]


def test_closed_connection_is_removed_from_hub(client, operator_token, operator_user):
    with client.websocket_connect(WS_PATH) as ws:
        _auth(ws, operator_token)
        assert notification_hub.connection_count(operator_user.id) == 1

    deadline = time.monotonic() + 2
    while notification_hub.connection_count(operator_user.id) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert notification_hub.connection_count(operator_user.id) == 0


def test_notification_remains_persisted_without_websocket(
    client, admin_token, operator_token, operator_user, bearer
):
    admin = bearer(admin_token)
    recipient = bearer(operator_token)
    ticket = _ticket(client, admin)
    _assign(client, admin, ticket, str(operator_user.id))

    unread = client.get("/api/v1/notifications/unread-count", headers=recipient)
    assert unread.status_code == 200
    assert unread.json()["count"] == 1
    listing = client.get("/api/v1/notifications", headers=recipient).json()
    assert listing["items"][0]["ticket_id"] == ticket["id"]


def test_reconnect_and_synchronize_after_disconnect(
    client, admin_token, operator_token, operator_user, bearer
):
    admin = bearer(admin_token)
    recipient = bearer(operator_token)

    with client.websocket_connect(WS_PATH) as ws:
        _auth(ws, operator_token)
        # Desconecta sem receber nada.
        ws.close()

    ticket = _ticket(client, admin)
    _assign(client, admin, ticket, str(operator_user.id))

    # A sincronização usa a API persistente, não mensagens perdidas do socket.
    with client.websocket_connect(WS_PATH) as ws:
        _auth(ws, operator_token)
        listing = client.get("/api/v1/notifications", headers=recipient).json()
        assert listing["total"] == 1
        assert listing["items"][0]["id"]
