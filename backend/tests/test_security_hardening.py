"""Testes da Fase 5: endurecimento de sessão, WebSocket, rate limit e integridade."""

import itertools

import pytest
from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, VALID_CNPJS
from factories import add_to_sprint, create_ticket, make_client, make_sprint, move_ticket
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from starlette.websockets import WebSocketDisconnect

from app.models.ticket import Ticket

WS_PATH = "/api/v1/ws/notifications"
_CLIENT_COUNTER = itertools.count()


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


# ---------------------------------------------------------------------------
# Headers, health e request ID
# ---------------------------------------------------------------------------


def test_request_id_and_security_headers(client):
    response = client.get("/api/v1/health/live", headers={"X-Request-ID": "test-request-1234"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == "test-request-1234"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_request_id_is_generated_when_absent(client):
    response = client.get("/api/v1/health/live")
    assert response.headers["x-request-id"]
    assert len(response.headers["x-request-id"]) == 32


def test_readiness_checks_database_and_storage(client):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"
    assert body["storage"] == "up"


def test_production_settings_reject_placeholder_secret_and_wildcard_cors():
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="x" * 32,
            cors_origins="https://kanzen.example",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="0123456789abcdef" * 2,
            cors_origins="*",
        )


def test_database_url_is_built_with_url_encoded_credentials():
    """Senhas com @ : / # % não podem quebrar o host da URL (Compose)."""
    from sqlalchemy.engine import make_url

    from app.core.config import Settings

    settings = Settings(
        database_url="",
        postgres_host="postgres",
        postgres_port=5432,
        postgres_user="kanzen",
        postgres_password="senha@7:com/barra#e%porcento",
        postgres_db="kanzen",
    )
    url = make_url(settings.database_url)
    assert url.username == "kanzen"
    assert url.password == "senha@7:com/barra#e%porcento"
    assert url.host == "postgres"
    assert url.port == 5432
    assert url.database == "kanzen"


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------


def test_login_rate_limit_blocks_after_repeated_failures(client, admin_user):
    for _ in range(10):
        response = _login(client, ADMIN_EMAIL, "senha-errada")
        assert response.status_code == 401

    blocked = _login(client, ADMIN_EMAIL, "senha-errada")
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]
    assert "Muitas tentativas" in blocked.json()["detail"]


# ---------------------------------------------------------------------------
# Validação e revogação de sessões
# ---------------------------------------------------------------------------


def test_user_name_cannot_be_only_whitespace(client, admin_token, bearer):
    response = client.post(
        "/api/v1/users",
        json={
            "name": "   ",
            "email": "espacos@kanzen.dev",
            "password": "Senha123",
            "role": "OPERATOR",
        },
        headers=bearer(admin_token),
    )
    assert response.status_code == 422


def test_password_change_revokes_refresh_tokens(client, admin_user, admin_token, bearer):
    response = client.put(
        f"/api/v1/users/{admin_user.id}",
        json={
            "name": admin_user.name,
            "email": admin_user.email,
            "role": "ADMIN",
            "password": "NovaSenha123!",
        },
        headers=bearer(admin_token),
    )
    assert response.status_code == 200, response.text

    # O refresh token emitido no login anterior foi revogado.
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert _login(client, ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 401
    assert _login(client, ADMIN_EMAIL, "NovaSenha123!").status_code == 200


def test_deactivation_revokes_refresh_tokens(client, operator_user, admin_token, bearer, login):
    operator_token = login("operator@kanzen.dev", "Oper12345!")
    assert operator_token
    operator_cookie = client.cookies.get("kanzen_refresh")
    assert operator_cookie

    response = client.patch(
        f"/api/v1/users/{operator_user.id}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert response.status_code == 200

    client.cookies.set("kanzen_refresh", operator_cookie)
    assert client.post("/api/v1/auth/refresh").status_code == 401


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------


def _ws_auth(ws, token: str) -> None:
    ws.send_json({"type": "auth", "token": token})
    assert ws.receive_json()["type"] == "auth_ok"


def test_websocket_expires_with_access_token(client, operator_user):
    import time
    from datetime import UTC, datetime, timedelta

    import jwt

    from app.core.config import get_settings

    settings = get_settings()
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(operator_user.id),
            "role": "OPERATOR",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(seconds=1),
            "jti": "test-expiry",
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with client.websocket_connect(WS_PATH) as ws:
        _ws_auth(ws, token)
        time.sleep(1.5)
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4408


def test_websocket_is_closed_when_user_is_deactivated(
    client, operator_user, operator_token, admin_token, bearer
):
    with client.websocket_connect(WS_PATH) as ws:
        _ws_auth(ws, operator_token)
        response = client.patch(
            f"/api/v1/users/{operator_user.id}/status",
            json={"is_active": False},
            headers=bearer(admin_token),
        )
        assert response.status_code == 200

        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4403


# ---------------------------------------------------------------------------
# Constraints de banco
# ---------------------------------------------------------------------------


def test_database_rejects_in_progress_without_assignee(
    client, db_session, admin_token, operator_user, bearer
):
    cnpj = VALID_CNPJS[next(_CLIENT_COUNTER) % len(VALID_CNPJS)]
    headers = bearer(admin_token)
    ticket = create_ticket(client, headers, make_client(client, headers, cnpj=cnpj))
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])
    move_ticket(
        client,
        headers,
        ticket["id"],
        target_status="IN_PROGRESS",
        assignee_id=str(operator_user.id),
    )

    with pytest.raises(IntegrityError):
        db_session.execute(update(Ticket).where(Ticket.id == ticket["id"]).values(assignee_id=None))
        db_session.commit()
    db_session.rollback()
