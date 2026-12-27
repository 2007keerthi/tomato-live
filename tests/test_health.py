"""Health check and the shared error shape."""

from app.services import health as health_service


def test_health_is_ok_when_both_are_up(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "postgres": "up", "redis": "up"}


def test_health_names_redis_when_it_is_down(client, monkeypatch):
    def down():
        raise ConnectionError("redis refused")

    monkeypatch.setattr(health_service.redis_client, "ping", down)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "postgres": "up", "redis": "down"}


def test_health_names_postgres_when_it_is_down(client, monkeypatch):
    def down():
        raise ConnectionError("postgres refused")

    monkeypatch.setattr(health_service.db, "ping", down)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "postgres": "down", "redis": "up"}


def test_unknown_route_uses_the_error_shape(client):
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "No route for GET /missing", "details": []}
    }


def test_broken_json_is_a_validation_error(client):
    response = client.post("/api/auth/login", content=b"{", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"]
