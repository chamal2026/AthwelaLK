import httpx2

from app.services import gov_fetch
from tests.conftest import admin_headers, register

PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"


def fake_site(request):
    if request.url.path == "/forms.html":
        return httpx2.Response(200, headers={"content-type": "text/html"},
                               content=b'<html><body><a href="/files/form1.pdf">Form One</a> <a href="/x.html">no</a></body></html>')
    if request.url.path == "/":
        return httpx2.Response(200, headers={"content-type": "text/html"},
                               content=b'<html><body><h1>Driving licences</h1><a href="/files/form1.pdf">Form One</a></body></html>')
    if request.url.path.endswith(".pdf"):
        return httpx2.Response(200, headers={"content-type": "application/pdf"}, content=PDF)
    if request.url.path == "/go":
        return httpx2.Response(302, headers={"location": "http://127.0.0.1/secret"})
    return httpx2.Response(404)


def use_fake(monkeypatch):
    gov_fetch.set_transport(httpx2.MockTransport(fake_site))


def test_import_discover_download(client, seeded, monkeypatch, tmp_path):
    use_fake(monkeypatch)
    monkeypatch.setattr("app.core.app_settings.app_settings.STORAGE_DIR", str(tmp_path))
    a = admin_headers(client)
    links = client.post("/api/v1/admin/documents/discover", headers=a, json={"url": "https://www.dmt.gov.lk/forms.html"}).json()
    assert links["items"][0]["file_name"] == "form1.pdf"
    r = client.post("/api/v1/admin/documents/import-url", headers=a,
                    json={"url": "https://www.dmt.gov.lk/files/form1.pdf", "title": "ZZ Form One"})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["has_file"] and doc["source_name"] == "www.dmt.gov.lk"
    h = register(client)
    pub = client.get("/api/v1/documents?q=ZZ", headers=h).json()
    assert pub["total"] == 1
    d = client.get(f"/api/v1/documents/{doc['document_id']}/download")
    assert d.status_code == 200 and d.content == PDF
    again = client.post(f"/api/v1/admin/documents/{doc['document_id']}/refresh", headers=a)
    assert again.json()["message"] == "Already up to date."
    assert client.delete(f"/api/v1/admin/documents/{doc['document_id']}", headers=a).status_code == 200
    assert client.get(f"/api/v1/documents/{doc['document_id']}/download").status_code == 404


def test_blocked_websites(client, seeded, monkeypatch):
    use_fake(monkeypatch)
    a = admin_headers(client)
    for url in ("https://example.com/a.pdf", "http://127.0.0.1/a.pdf", "https://evilgov.lk/a.pdf",
                "https://dmt.gov.lk.evil.com/a.pdf", "ftp://dmt.gov.lk/a.pdf", "https://www.gov.lk/a.pdf"):
        r = client.post("/api/v1/admin/documents/import-url", headers=a, json={"url": url})
        assert r.status_code == 400 and r.json()["error"]["code"] == "fetch_failed", url
    # redirect to a local address is refused
    r = client.post("/api/v1/admin/documents/import-url", headers=a, json={"url": "https://www.dmt.gov.lk/go"})
    assert r.status_code == 400


def test_upload_document_and_unpublish(client, seeded, tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.app_settings.app_settings.STORAGE_DIR", str(tmp_path))
    a = admin_headers(client)
    r = client.post("/api/v1/admin/documents/upload", headers=a, data={"title": "ZZ Village leaflet"},
                    files={"file": ("leaflet.txt", b"Grama Niladhari office opens at 8.30", "text/plain")})
    assert r.status_code == 201
    did = r.json()["document_id"]
    assert client.get(f"/api/v1/documents/{did}/download").status_code == 200
    client.patch(f"/api/v1/admin/documents/{did}", headers=a, json={"is_published": False})
    assert client.get(f"/api/v1/documents/{did}/download").status_code == 404


def test_source_list_editable(client, seeded, monkeypatch):
    use_fake(monkeypatch)
    a = admin_headers(client)
    assert client.post("/api/v1/admin/sources", headers=a, json={"name": "Test", "domain": "example.lk"}).status_code == 201
    r = client.post("/api/v1/admin/documents/discover", headers=a, json={"url": "https://example.lk/forms.html"})
    assert r.status_code == 200


def test_qa_flow(client, seeded):
    h = register(client)
    r = client.post("/api/v1/qa", headers=h, json={"question": "How long does a passport take to arrive?"})
    assert r.status_code == 201
    qid = r.json()["question_id"]
    assert client.get("/api/v1/qa").json()["total"] >= 1
    a = admin_headers(client)
    r = client.patch(f"/api/v1/admin/qa/{qid}", headers=a, json={"answer": "Please check the official site."})
    assert r.json()["answered_at"]
    assert any(q["answer"] for q in client.get("/api/v1/qa").json()["items"])
    client.patch(f"/api/v1/admin/qa/{qid}", headers=a, json={"is_visible": False})
    assert all(q["question_id"] != qid for q in client.get("/api/v1/qa").json()["items"])


def test_contact_and_public_stats(client, seeded):
    r = client.post("/api/v1/contact", json={"name": "A", "email": "a@b.lk", "message": "Hello team"})
    assert r.status_code == 201
    a = admin_headers(client)
    assert client.get("/api/v1/admin/messages", headers=a).json()["total"] >= 1
    stats = client.get("/api/v1/stats/public").json()
    assert stats["members"] >= 1


def test_admin_knowledge_crud(client, seeded):
    a = admin_headers(client)
    d = client.post("/api/v1/admin/departments", headers=a, json={"department_name": "ZZ Dept"}).json()
    s = client.post("/api/v1/admin/services", headers=a, json={"department_id": d["department_id"], "service_name": "ZZ Svc"})
    assert s.status_code == 201
    sid = s.json()["service_id"]
    r = client.post(f"/api/v1/admin/services/{sid}/requirements", headers=a, json={"title": "ZZ Req", "how_to_obtain": "Office"})
    assert r.status_code == 201
    f = client.post(f"/api/v1/admin/services/{sid}/forms", headers=a, json={"form_name": "ZZ Form", "form_url": "https://gov.lk/f"})
    fid = f.json()["form_id"]
    g = client.put(f"/api/v1/admin/forms/{fid}/guide", headers=a, json={"title": "Fill", "steps": "One\nTwo"})
    assert g.status_code == 200
    detail = client.get(f"/api/v1/admin/services/{sid}", headers=a).json()
    assert len(detail["requirements"]) == 1 and detail["forms"][0]["has_guide"]
    assert client.get(f"/api/v1/services/{sid}/checklist").status_code == 200
    assert client.delete(f"/api/v1/admin/services/{sid}", headers=a).status_code == 200
    assert client.delete(f"/api/v1/admin/departments/{d['department_id']}", headers=a).status_code == 200


def test_only_four_default_sources(client, seeded):
    a = admin_headers(client)
    items = client.get("/api/v1/admin/sources", headers=a).json()["items"]
    domains = {i["domain"] for i in items}
    assert {"dmt.gov.lk", "ird.gov.lk", "gic.gov.lk", "immigration.gov.lk"} <= domains
    assert not domains & {"gov.lk", "drp.gov.lk", "rgd.gov.lk"}
    assert all(i["start_url"] for i in items if i["domain"] in ("dmt.gov.lk", "gic.gov.lk"))


def test_sync_source(client, seeded, monkeypatch, tmp_path):
    use_fake(monkeypatch)
    monkeypatch.setattr("app.core.app_settings.app_settings.STORAGE_DIR", str(tmp_path))
    a = admin_headers(client)
    items = client.get("/api/v1/admin/sources", headers=a).json()["items"]
    dmt = next(i for i in items if i["domain"] == "dmt.gov.lk")
    r = client.post(f"/api/v1/admin/sources/{dmt['source_id']}/sync", headers=a)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["added"] == 1 and body["errors"] == []
    again = client.post(f"/api/v1/admin/sources/{dmt['source_id']}/sync", headers=a).json()
    assert again["added"] == 0 and again["skipped"] == 1
    after = next(i for i in client.get("/api/v1/admin/sources", headers=a).json()["items"] if i["domain"] == "dmt.gov.lk")
    assert after["last_synced_at"]
    # a start page outside the source's website is refused
    bad = client.put(f"/api/v1/admin/sources/{dmt['source_id']}", headers=a,
                     json={"name": dmt["name"], "domain": "dmt.gov.lk", "start_url": "https://example.com/"})
    assert bad.status_code == 400


def test_public_plans_list(client, seeded):
    r = client.get("/api/v1/plans")
    assert r.status_code == 200
    names = [p["name"] for p in r.json()["items"]]
    assert {"Free", "Standard", "Pro"} <= set(names)
    assert {"monthly_credits", "daily_message_limit", "price_label"} <= set(r.json()["items"][0])
