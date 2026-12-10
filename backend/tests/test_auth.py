"""Testes de autenticação: login, refresh, logout e acesso protegido."""

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


def test_login_success(client, admin_user):
    response = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == ADMIN_EMAIL
    assert body["user"]["role"] == "ADMIN"
    # Nunca expor dados sensíveis.
    assert "password" not in response.text
    assert "password_hash" not in response.text
    # Refresh token em cookie HttpOnly + SameSite.
    set_cookie = response.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=strict" in set_cookie


def test_login_wrong_password(client, admin_user):
    response = _login(client, ADMIN_EMAIL, "senha-errada-123")
    assert response.status_code == 401
    assert response.json()["detail"] == "Credenciais inválidas."


def test_login_unknown_user(client, admin_user):
    response = _login(client, "naoexiste@kanzen.dev", "qualquer-senha-123")
    assert response.status_code == 401
    # Mesma mensagem do caso anterior (evita enumeração de usuários).
    assert response.json()["detail"] == "Credenciais inválidas."


def test_login_inactive_user(client, admin_user, db_session):
    from app.models import User

    user = db_session.query(User).filter_by(email=ADMIN_EMAIL).one()
    user.is_active = False
    db_session.commit()

    response = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert response.status_code == 401
    assert response.json()["detail"] == "Usuário inativo."


def test_login_invalid_payload(client, admin_user):
    response = client.post("/api/v1/auth/login", json={"email": "invalido", "password": ""})
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Endpoint autenticado
# ---------------------------------------------------------------------------


def test_me_returns_authenticated_user(client, admin_user, admin_token, bearer):
    response = client.get("/api/v1/auth/me", headers=bearer(admin_token))
    assert response.status_code == 200
    assert response.json()["email"] == ADMIN_EMAIL


def test_me_without_token(client, admin_user):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_token(client, admin_user, bearer):
    response = client.get("/api/v1/auth/me", headers=bearer("token-invalido"))
    assert response.status_code == 401


def test_inactive_user_token_is_rejected(client, admin_user, login, bearer, db_session):
    from app.models import User

    token = login(ADMIN_EMAIL, ADMIN_PASSWORD)
    user = db_session.query(User).filter_by(email=ADMIN_EMAIL).one()
    user.is_active = False
    db_session.commit()

    response = client.get("/api/v1/auth/me", headers=bearer(token))
    assert response.status_code == 403
    assert response.json()["detail"] == "Usuário inativo."


# ---------------------------------------------------------------------------
# Refresh token
# ---------------------------------------------------------------------------


def test_refresh_rotates_session(client, admin_user):
    _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    first_cookie = client.cookies.get("kanzen_refresh")
    assert first_cookie

    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert response.json()["access_token"]
    # Rotação: novo cookie diferente do anterior.
    second_cookie = client.cookies.get("kanzen_refresh")
    assert second_cookie
    assert second_cookie != first_cookie


def test_refresh_with_old_rotated_token_is_rejected(client, admin_user):
    """Reuso de refresh token revogado → 401 (e demais sessões revogadas)."""
    _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    old_cookie = client.cookies.get("kanzen_refresh")

    assert client.post("/api/v1/auth/refresh").status_code == 200
    new_cookie = client.cookies.get("kanzen_refresh")
    assert new_cookie != old_cookie

    # Reaproveita o token antigo → recusado.
    client.cookies.delete("kanzen_refresh")
    client.cookies.set("kanzen_refresh", old_cookie)
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 401

    # A sessão nova também foi revogada (detecção de roubo de token).
    client.cookies.delete("kanzen_refresh")
    client.cookies.set("kanzen_refresh", new_cookie)
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_refresh_without_cookie(client, admin_user):
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 401


def test_refresh_with_unknown_token(client, admin_user):
    client.cookies.set("kanzen_refresh", "token-inexistente")
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 401


def test_refresh_blocked_for_inactive_user(client, admin_user, db_session):
    from app.models import User

    _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    user = db_session.query(User).filter_by(email=ADMIN_EMAIL).one()
    user.is_active = False
    db_session.commit()

    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 401


def test_refresh_rejects_foreign_origin(client, admin_user):
    """Proteção CSRF: Origin fora da lista permitida → 403."""
    _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    response = client.post("/api/v1/auth/refresh", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------


def test_logout_revokes_session(client, admin_user):
    _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.cookies.get("kanzen_refresh")

    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204

    # Cookie limpo e sessão revogada.
    assert not client.cookies.get("kanzen_refresh")
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_logout_is_idempotent(client, admin_user):
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204


# ---------------------------------------------------------------------------
# Proteção de rotas
# ---------------------------------------------------------------------------


def test_protected_endpoint_requires_token(client, admin_user):
    response = client.get("/api/v1/users")
    assert response.status_code == 401


def test_protected_endpoint_rejects_invalid_token(client, admin_user, bearer):
    response = client.get("/api/v1/users", headers=bearer("abc.def.ghi"))
    assert response.status_code == 401


def test_operator_can_access_protected_endpoint(client, operator_user, operator_token, bearer):
    response = client.get("/api/v1/users", headers=bearer(operator_token))
    assert response.status_code == 200


def test_access_token_is_not_in_cookie(client, admin_user):
    """Access token não deve ser gravado em cookie (mantido em memória no frontend)."""
    response = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    set_cookie = response.headers.get("set-cookie", "").lower()
    assert "access_token" not in set_cookie
