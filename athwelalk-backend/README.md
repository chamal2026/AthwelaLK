# AthwelaLK backend - database part

FastAPI + SQLAlchemy 2 + PostgreSQL (psycopg 3). 14 tables and 1 view. Content is stored in
English, Sinhala (`*_si`) and Tamil (`*_ta`).

## 1. Create the database (pgAdmin 4 or psql)

In the `psql` shell as the `postgres` user:

```sql
CREATE ROLE athwelalk_dev LOGIN PASSWORD 'your_password';
CREATE DATABASE athwelalkdb OWNER athwelalk_dev ENCODING 'UTF8';
```
## 2. Connect the API

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   |   source .venv/bin/activate   (macOS/Linux)
pip install -r requirements.txt
create .env  and add these        (then put your real password in .env)
DB_CONNECTION=postgresql
POSTGRES_DB=athwelalkdb
POSTGRES_USERNAME=athwelalk_dev
POSTGRES_PASSWORD=your password
DB_HOST=127.0.0.1
DB_PORT=5432

python run.py
```

Check: http://127.0.0.1:8000/health/db  ->  `{"status": "ok", ...}`
Docs:  http://127.0.0.1:8000/docs  (try `/services?lang=si`)

`.env` variables: `DB_CONNECTION`, `POSTGRES_DB`, `POSTGRES_USERNAME`, `POSTGRES_PASSWORD`,
`DB_HOST`, `DB_PORT`. Every value is read from `.env` (there are no defaults in `config.py`).

**Tables are created automatically when you run `python run.py`** (missing ones only; existing data is never touched) and the terminal prints what was created. `database/database_schema.sql` is the same schema as plain SQL, for pgAdmin/psql.

## 3. Use the database in a new endpoint (pattern for the backend team)

```python
from fastapi import Depends
from sqlalchemy.orm import Session
from app.db import db_connection
from app.models.pg_models import Service
from app.i18n import localized

@app.get("/example")
def example(lang: str = "en", db: Session = Depends(db_connection)):
    return [localized(s, "service_name", lang) for s in db.query(Service).all()]
```

`localized(obj, "field", lang)` returns the Sinhala/Tamil text, or English when the translation is empty.

## 4. Changing the schema

1. Edit `app/models/pg_models.py` **and** `database/database_schema.sql` (same names).
2. Apply the change to your database (e.g. `ALTER TABLE ...` in pgAdmin).
3. Run `python -m scripts.verify_models` - it must print `OK`.
4. Tell the team, because everyone must apply the same change.

## Tables

| Group | Tables |
|---|---|
| Users | `users` |
| Knowledge base | `departments`, `services`, `requirements`, `service_requirements`, `offices`, `office_services`, `forms`, `knowledge_base_references` |
| Citizen data | `applications`, `application_requirements`, `document_check_results`, `notifications` |
| AI | `ai_queries` (redacted text only - never personal data) |
| View | `v_application_progress` (completion % per application) |

Privacy rule: no NIC numbers, document numbers or uploaded files are stored anywhere.

## 5. Whole-project setup

Authentication, chat, checklists, documents and the admin API were added on top of this database layer. For the
full run instructions (backend, frontend, Ollama) see the main `README.md`, and `docs/PROJECT_NOTES.md` for the notes
about sources, retrieval limits and credits. Copy `.env.example` to `.env`; the extra settings there are optional.
