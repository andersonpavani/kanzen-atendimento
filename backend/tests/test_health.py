"""Testes do health check e do endpoint raiz."""


def test_root_returns_information(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["api"] == "/api/v1"
    assert body["docs"] == "/docs"
    assert "version" in body


def test_root_does_not_expose_secrets(client):
    response = client.get("/")
    content = response.text.lower()
    assert "secret" not in content
    assert "password" not in content
    assert "postgres" not in content


def test_health_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"
    # Não expor informações sensíveis.
    assert "url" not in body
    assert "host" not in body


def test_openapi_available(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/auth/login" in paths
