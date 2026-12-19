from app.services import llm
from tests.conftest import register


def ask(client, h, text, cid=None):
    url = f"/api/v1/chat/conversations/{cid}/messages" if cid else "/api/v1/chat/messages"
    r = client.post(url, headers=h, json={"content": text})
    assert r.status_code == 201, r.text
    return r.json()


def test_fallback_answer_uses_database(client, seeded, no_llm, quokka):
    h = register(client)
    out = ask(client, h, "What do I need for quokka permit?")
    text = out["assistant_message"]["content"]
    assert "ZZ Quokka certificate" in text
    assert out["assistant_message"]["sources"]


def test_unknown_question_is_honest(client, seeded, no_llm):
    h = register(client)
    text = ask(client, h, "zxqv plorb wumble")["assistant_message"]["content"]
    assert "could not find" in text.lower()


def test_llm_answer_is_used_when_available(client, seeded, quokka, monkeypatch):
    monkeypatch.setattr(llm, "is_available", lambda force=False: True)
    monkeypatch.setattr(llm, "chat", lambda messages, **k: "FAKE LLAMA ANSWER")
    h = register(client)
    out = ask(client, h, "What do I need for quokka permit?")
    assert "FAKE LLAMA ANSWER" in out["assistant_message"]["content"]
    assert out["assistant_message"]["ai_mode"] == "ollama"


def test_history_rename_delete_are_per_user(client, seeded, no_llm, quokka):
    h1, h2 = register(client), register(client, "other@example.lk")
    cid = ask(client, h1, "quokka permit please")["conversation"]["conversation_id"]
    assert len(client.get("/api/v1/chat/conversations", headers=h1).json()["items"]) == 1
    assert client.get("/api/v1/chat/conversations", headers=h2).json()["total"] == 0
    assert client.get(f"/api/v1/chat/conversations/{cid}", headers=h2).status_code == 404
    r = client.patch(f"/api/v1/chat/conversations/{cid}", headers=h1, json={"title": "My passport"})
    assert r.json()["title"] == "My passport"
    assert client.delete(f"/api/v1/chat/conversations/{cid}", headers=h1).status_code == 200
    assert client.get(f"/api/v1/chat/conversations/{cid}", headers=h1).status_code == 404


def test_checklist_flow(client, seeded, no_llm, quokka):
    h = register(client)
    cid = ask(client, h, "What do I need for quokka permit?")["conversation"]["conversation_id"]
    c = client.post(f"/api/v1/chat/conversations/{cid}/checklist", headers=h)
    assert c.status_code == 201
    cl = c.json()
    assert cl["progress"]["total"] >= 2 and cl["progress"]["left"] == cl["progress"]["total"]
    # a second press is refused (the chat shows the existing checklist)
    assert client.post(f"/api/v1/chat/conversations/{cid}/checklist", headers=h).status_code == 409
    # cannot finish early
    r = client.post(f"/api/v1/checklists/{cl['checklist_id']}/done", headers=h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "checklist_incomplete"
    for item in cl["items"]:
        r = client.patch(f"/api/v1/checklists/{cl['checklist_id']}/items/{item['item_id']}", headers=h, json={"is_done": True})
        assert r.status_code == 200
    detail = client.get(f"/api/v1/checklists/{cl['checklist_id']}", headers=h).json()
    assert detail["progress"]["left"] == 0
    assert client.post(f"/api/v1/checklists/{cl['checklist_id']}/done", headers=h).json()["status"] == "done"
    assert client.get("/api/v1/checklists?status=done", headers=h).json()["total"] == 1
    assert client.get("/api/v1/checklists?status=todo", headers=h).json()["total"] == 0
    assert client.post(f"/api/v1/checklists/{cl['checklist_id']}/reopen", headers=h).json()["status"] == "todo"
    # guide per item
    form_item = next(i for i in cl["items"] if i["has_guide"])
    g = client.get(f"/api/v1/checklists/{cl['checklist_id']}/items/{form_item['item_id']}/guide", headers=h)
    assert g.status_code == 200 and g.json()["steps"]
    # a conversation with a checklist cannot be deleted
    assert client.delete(f"/api/v1/chat/conversations/{cid}", headers=h).status_code == 409
    assert client.delete(f"/api/v1/checklists/{cl['checklist_id']}", headers=h).status_code == 200
    assert client.delete(f"/api/v1/chat/conversations/{cid}", headers=h).status_code == 200


def test_checklists_are_private(client, seeded, no_llm, quokka):
    h1, h2 = register(client), register(client, "other@example.lk")
    cid = ask(client, h1, "quokka permit")["conversation"]["conversation_id"]
    cl = client.post(f"/api/v1/chat/conversations/{cid}/checklist", headers=h1).json()
    assert client.get(f"/api/v1/checklists/{cl['checklist_id']}", headers=h2).status_code == 404
