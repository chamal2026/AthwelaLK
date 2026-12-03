"""SCRUM-41 health check and SCRUM-23 error format and planned routes."""
from fastapi.testclient import TestClient

from app.main import app


def test_home(client):
    assert client.get("/").json() == {"message": "AthwelaLK API running"}


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"] == "up"


def test_health_db_keeps_working(client):
    r = client.get("/health/db")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_unknown_url_uses_error_format(client):
    r = client.get("/api/v1/nothing-here")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_wrong_method_uses_error_format(client):
    r = client.delete("/health")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "method_not_allowed"


def test_validation_error_lists_fields(client):
    r = client.get("/api/v1/services", params={"limit": 0})
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "query.limit"


def test_unexpected_error_is_hidden(db):
    @app.get("/__boom", include_in_schema=False)
    def boom():
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/__boom")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "server_error", "message": "Something went wrong on the server."}}


def test_planned_routes_answer_501(client):
    calls = [
        ("post", "/api/v1/auth/register",
         {"full_name": "A B", "email": "a@b.lk", "password": "password123"}),
        ("post", "/api/v1/auth/login", {"email": "a@b.lk", "password": "x"}),
        ("get", "/api/v1/auth/me", None),
        ("post", "/api/v1/applications", {"service_id": 1}),
        ("get", "/api/v1/applications", None),
        ("get", "/api/v1/applications/1", None),
        ("patch", "/api/v1/applications/1/items/2", {"status": "completed"}),
        ("post", "/api/v1/ai/identify-service", {"query": "new passport"}),
        ("post", "/api/v1/ai/chat", {"message": "hello"}),
    ]
    for method, url, body in calls:
        r = getattr(client, method)(url, json=body) if body is not None else getattr(client, method)(url)
        assert r.status_code == 501, url
        assert r.json()["error"]["code"] == "not_implemented"


def test_planned_request_is_still_validated(client):
    r = client.post("/api/v1/auth/register", json={"full_name": "A", "email": "bad", "password": "short"})
    assert r.status_code == 422


def test_docs_list_the_versioned_paths(client):
    paths = client.get("/openapi.json").json()["paths"]
    for path in ("/health", "/api/v1/services", "/api/v1/services/{service_id}/checklist",
                 "/api/v1/departments", "/api/v1/offices", "/api/v1/auth/login"):
        assert path in paths
