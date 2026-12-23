from app.models.ext_models import FeatureFlag, Plan
from tests.conftest import admin_headers, register


def test_register_login_me(client, seeded):
    h = register(client)
    me = client.get("/api/v1/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["email"] == "citizen@example.lk"
    assert "password" not in me.text
    ok = client.post("/api/v1/auth/login", json={"email": "citizen@example.lk", "password": "password123"})
    assert ok.status_code == 200
    bad = client.post("/api/v1/auth/login", json={"email": "citizen@example.lk", "password": "wrongpass1"})
    assert bad.status_code == 401


def test_duplicate_email_and_no_token(client, seeded):
    register(client)
    r = client.post("/api/v1/auth/register", json={"full_name": "X Y", "email": "citizen@example.lk", "password": "password123"})
    assert r.status_code == 409
    assert client.get("/api/v1/auth/me").status_code == 401


def test_citizen_cannot_use_admin(client, seeded):
    h = register(client)
    assert client.get("/api/v1/admin/dashboard", headers=h).status_code == 403
    assert client.get("/api/v1/admin/dashboard").status_code == 401
    assert client.get("/api/v1/admin/dashboard", headers=admin_headers(client)).status_code == 200


def test_blocked_user_is_refused(client, seeded):
    h = register(client)
    uid = client.get("/api/v1/auth/me", headers=h).json()["user_id"]
    a = admin_headers(client)
    assert client.patch(f"/api/v1/admin/users/{uid}", headers=a, json={"is_blocked": True}).status_code == 200
    r = client.get("/api/v1/auth/me", headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "account_blocked"


def test_admin_cannot_block_self(client, seeded):
    a = admin_headers(client)
    me = client.get("/api/v1/auth/me", headers=a).json()["user_id"]
    r = client.patch(f"/api/v1/admin/users/{me}", headers=a, json={"is_blocked": True})
    assert r.status_code == 400


def test_feature_lock(client, seeded, no_llm):
    h = register(client)
    a = admin_headers(client)
    assert client.patch("/api/v1/admin/features/chat", headers=a, json={"is_enabled": False}).status_code == 200
    r = client.post("/api/v1/chat/messages", headers=h, json={"content": "passport"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "feature_locked"
    flags = {f["key"]: f["is_enabled"] for f in client.get("/api/v1/features").json()["items"]}
    assert flags["chat"] is False


def test_registration_can_be_locked(client, seeded):
    a = admin_headers(client)
    client.patch("/api/v1/admin/features/registration", headers=a, json={"is_enabled": False})
    r = client.post("/api/v1/auth/register", json={"full_name": "A B", "email": "n@example.lk", "password": "password123"})
    assert r.status_code == 403


def test_daily_limit_and_credits(client, seeded, no_llm, sample):
    h = register(client)
    uid = client.get("/api/v1/auth/me", headers=h).json()["user_id"]
    a = admin_headers(client)
    client.patch(f"/api/v1/admin/users/{uid}", headers=a, json={"daily_limit_override": 1})
    assert client.post("/api/v1/chat/messages", headers=h, json={"content": "hello there"}).status_code == 201
    r = client.post("/api/v1/chat/messages", headers=h, json={"content": "hello again"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "daily_limit_reached"
    u = client.get("/api/v1/me/usage", headers=h).json()
    assert u["credits_used"] >= 1 and u["messages_today"] == 1
    client.patch(f"/api/v1/admin/users/{uid}", headers=a, json={"daily_limit_override": 50, "credits_override": 1})
    r = client.post("/api/v1/chat/messages", headers=h, json={"content": "one more"})
    assert r.status_code == 402 and r.json()["error"]["code"] == "credits_exhausted"


def test_plans_crud(client, seeded):
    a = admin_headers(client)
    body = {"name": "ZZ Plan", "monthly_credits": 5, "daily_message_limit": 2, "data_limit_mb": 1, "price_label": "Test"}
    r = client.post("/api/v1/admin/plans", headers=a, json=body)
    assert r.status_code == 201
    pid = r.json()["plan_id"]
    assert client.post("/api/v1/admin/plans", headers=a, json=body).status_code == 409
    assert client.put(f"/api/v1/admin/plans/{pid}", headers=a, json={**body, "monthly_credits": 9}).json()["monthly_credits"] == 9
    assert client.delete(f"/api/v1/admin/plans/{pid}", headers=a).status_code == 200
    default = next(p for p in client.get("/api/v1/admin/plans", headers=a).json()["items"] if p["is_default"])
    assert client.delete(f"/api/v1/admin/plans/{default['plan_id']}", headers=a).status_code == 409
