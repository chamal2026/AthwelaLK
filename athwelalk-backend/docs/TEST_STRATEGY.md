# Test strategy (starting draft - Jira SCRUM-43)

**Goal:** show that the main user journeys work and that mistakes are caught early, without a heavy process.

| Level | What | Tool | Where |
|---|---|---|---|
| Unit / API | Each endpoint: success, validation error, permission error | pytest + FastAPI TestClient, real PostgreSQL | `athwelalk-backend/tests` |
| Isolation | Every test runs inside a transaction that is rolled back, so the dev database stays clean | `conftest.py` | same |
| External services | Ollama, translation and government websites are replaced by fakes (monkeypatch / `httpx2.MockTransport`) so tests are repeatable and offline | pytest | same |
| Frontend unit | Small helper functions | Vitest (`npm test`) | `athwelalk-frontend/src/**/*.spec.ts` |
| Manual | Voice input, Sinhala/Tamil answers, real Ollama, phone layout, rotating landing images | checklist below | - |

Run: `cd athwelalk-backend && python -m pytest -q`.

**Manual checklist (before the demo):** register, sign in, ask a question, speak a question (Chrome), create a checklist,
tick all items and press Done, press Ask More, press How to fill, post a Q&A question and answer it as admin, lock the chat
feature and see the message, block a user, upload and download a document, open every page at 390 px width.

**Entry / exit:** tests run on every pull request; a pull request merges only when all tests pass.

**Known gaps:** no browser-automation tests yet (a good next task); load testing not done; Sinhala/Tamil quality is
checked by people, not by tests.
