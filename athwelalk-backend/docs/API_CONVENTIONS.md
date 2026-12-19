# AthwelaLK API conventions

Written for SCRUM-23 (Define API Structure). These are the rules every endpoint follows so the
Angular app, the AI service and the database code all fit together. Anything marked **proposed**
should be confirmed in the Pull Request review.

## 1. Folder structure

```text
athwelalk-backend/
├── run.py                     starts the server (python run.py)
├── requirements.txt
├── docs/
│   ├── API_CONVENTIONS.md     this file
│   └── sample_data.sql        optional test rows for trying the routes
├── tests/                     pytest (python -m pytest -q)
└── app/
    ├── main.py                wires CORS, errors and routers together. No endpoints here.
    ├── config.py              database settings from .env            (Kasun)
    ├── i18n.py                localized(): English / Sinhala / Tamil  (Kasun)
    ├── core/
    │   ├── app_settings.py    API name, version, prefix, CORS origins
    │   ├── errors.py          the one error format
    │   └── pagination.py      ?limit= and ?offset=
    ├── db/                    engine, session, db_connection          (Kasun)
    ├── models/pg_models.py    the 14 tables                            (Kasun)
    ├── schemas/               request and response shapes (Pydantic)
    └── routers/               one file per group of endpoints
```

A request travels: **router** (URL, input checks) → **database** through `Depends(db_connection)`
→ **schema** (what is sent back). Business logic that is bigger than a query (AI matching, checklist
building) goes into a new `app/services/` folder when the first such task starts. It does not exist yet.

## 2. URLs

| Rule | Example |
|---|---|
| Health checks have no prefix | `GET /health` |
| Everything else starts with `/api/v1` | `GET /api/v1/services` |
| Nouns in the plural, lower case, hyphens if needed | `/services`, `/offices` |
| One item: add its id | `/services/12` |
| Something that belongs to an item: nest it | `/services/12/checklist` |
| Filters are query parameters | `/offices?district=Colombo&service_id=12` |

The version in the URL (`v1`) changes only when an existing response is changed in a way that would
break the frontend.

## 3. JSON

- Field names are `snake_case` and match the database columns (`service_name`, `official_source_url`).
- Dates are ISO text: `2026-12-04`. Date and time: `2026-12-04T09:30:00`.
- `null` means "no value". Fields are never left out.
- Ids are numbers.

## 4. Languages

Text content comes in English, Sinhala and Tamil. Send `?lang=en`, `?lang=si` or `?lang=ta`
(default `en`). If a translation is missing, the English text is returned, so the app never shows an
empty field. Any other value is a `422` error. The server uses `localized()` from `app/i18n.py`.

## 5. Lists and paging

Every list endpoint returns an object, never a bare array:

```json
{ "items": [ ... ], "total": 37 }
```

`total` is how many rows match in all. Page with `?limit=` (1 to 100, default 50) and `?offset=`
(default 0).

## 6. Errors

Every error, including the ones FastAPI raises by itself, uses one shape:

```json
{ "error": { "code": "service_not_found", "message": "Service 5 was not found." } }
```

Validation errors (`422`) add `details`, one entry per bad field:

```json
{ "error": { "code": "validation_error", "message": "The request is not valid.",
             "details": [ { "field": "query.limit", "message": "Input should be greater than or equal to 1" } ] } }
```

`code` is for the Angular app to switch on and never changes once released. `message` is for people.

| Status | When | Typical `code` |
|---|---|---|
| 200 | Success | |
| 201 | Something was created | |
| 400 | The request is wrong in a way validation can't catch | `bad_request` |
| 401 | Not signed in, or the token is wrong | `unauthorized` |
| 403 | Signed in but not allowed | `forbidden` |
| 404 | The item or the URL does not exist | `service_not_found`, `scenario_not_found`, `not_found` |
| 405 | Wrong HTTP method | `method_not_allowed` |
| 422 | A field is missing or invalid | `validation_error` |
| 500 | A bug on the server (details are logged, never sent) | `server_error` |
| 501 | Planned, not built yet | `not_implemented` |
| 503 | The database cannot be reached | `service_unavailable` |

In code, raise `ApiError` (or `not_found(...)`, `bad_request(...)`) from `app/core/errors.py`.
Do not raise `HTTPException` in new endpoints.

The two health endpoints are the only exception: `/health` answers `{"status": "ok", ...}` (or `503`
with `"status": "degraded"`) so a monitor can read it without knowing our error format.

## 7. Security (proposed, for later tasks)

- Sign-in with email and password; the API gives back a Bearer token that the app sends as
  `Authorization: Bearer <token>`.
- Roles are `citizen` and `admin` (the database already checks these two values).
- A citizen can only see their own applications; asking for someone else's returns `404`, not `403`.
- Passwords are stored only as hashes. No NIC numbers, document numbers or uploaded files are stored
  (see the database README).
- The browser may only call the API from the origins in `CORS_ORIGINS` (default: the Angular dev
  server on port 4200).

## 8. Endpoints

**Built (public, no sign-in):**

| Method and path | What it does |
|---|---|
| `GET /` | "API running" |
| `GET /health` | API and database status |
| `GET /health/db` | PostgreSQL version and database name |
| `GET /api/v1/services?q=&department_id=&lang=&limit=&offset=` | Search and list services |
| `GET /api/v1/services/{service_id}` | One service with its scenarios and forms |
| `GET /api/v1/services/{service_id}/checklist?scenario=` | Requirements for a service in one scenario |
| `GET /api/v1/departments` and `/api/v1/departments/{id}` | Departments |
| `GET /api/v1/offices?district=&department_id=&service_id=` and `/api/v1/offices/{id}` | Offices, with a Google Maps link |

**Planned (answer `501 not_implemented` for now; request bodies are already in `/docs`):**

| Method and path | Owner task |
|---|---|
| `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | Authentication |
| `POST /api/v1/applications`, `GET /api/v1/applications`, `GET /api/v1/applications/{id}`, `PATCH /api/v1/applications/{id}/items/{app_req_id}` | Saved checklists and progress |
| `POST /api/v1/ai/identify-service`, `POST /api/v1/ai/chat` | AI assistant (Ollama) |

## 9. Adding a new endpoint

1. Add the response shape in `app/schemas/<name>.py`.
2. Add the route in `app/routers/<name>.py` and use `Depends(db_connection)` for the database.
3. If it is a new router file, add it to the `for module in (...)` line in `app/main.py`.
4. Return `ListResponse[...]` for lists and raise `ApiError` for errors.
5. Add a test in `tests/`, run `python -m pytest -q`, and update the table in section 8.

---

## Endpoint list (version 1.0)

Auth: send `Authorization: Bearer <token>` (from `/auth/login` or `/auth/register`).
Extra error codes: `402 credits_exhausted | data_limit_reached`, `429 daily_limit_reached | too_many_posts`,
`403 feature_locked | account_blocked`.

| Area | Endpoints |
|---|---|
| Account | `POST /auth/register`, `POST /auth/login`, `GET/PATCH /auth/me`, `POST /auth/change-password`, `GET /me/usage` |
| Public | `GET /stats/public`, `GET /features`, `GET /qa`, `POST /qa`, `POST /contact` |
| Information | `GET /services`, `/services/{id}`, `/services/{id}/checklist`, `/departments`, `/offices` |
| Chat | `GET/POST /chat/conversations`, `GET/PATCH/DELETE /chat/conversations/{id}`, `POST /chat/messages` (starts a chat), `POST /chat/conversations/{id}/messages`, `POST /chat/conversations/{id}/checklist` |
| Voice | `GET /voice/capabilities`, `POST /voice/transcribe` (optional server transcription) |
| Checklists | `GET /checklists?status=todo\|done`, `GET/PATCH/DELETE /checklists/{id}`, `PATCH /checklists/{id}/items/{item}`, `POST /checklists/{id}/done`, `POST /checklists/{id}/reopen`, `GET /checklists/{id}/items/{item}/guide` |
| Documents | `GET /documents`, `GET /documents/{id}/download` |
| Admin (admin role only) | `/admin/dashboard`, `/admin/users` (+`/{id}`, `/{id}/conversations/{cid}`), `/admin/plans`, `/admin/features`, `/admin/sources`, `/admin/qa`, `/admin/messages`, `/admin/departments`, `/admin/services` (+requirements, forms, guides), `/admin/offices`, `/admin/documents` (+`upload`, `import-url`, `discover`, `refresh`) |

Full details and try-it buttons: `http://127.0.0.1:8000/docs`.
