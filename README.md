# AthwelaLK

AI-powered government document checklist assistant for Sri Lankan citizens.
Group 1 project, C-Clarke International Institute (Jira key: SCRUM).

A citizen asks, in English, Sinhala or Tamil, what is needed for a government service. AthwelaLK finds the service
in a verified knowledge base, explains the documents, and turns the answer into a personal checklist the citizen
can tick off and come back to.

---

## Table of contents

1. [Scope](#1-scope)
2. [Technology](#2-technology)
3. [Project structure](#3-project-structure)
4. [Requirements](#4-requirements)
5. [Setup and run](#5-setup-and-run)
6. [Configuration (.env)](#6-configuration-env)
7. [Using the system](#7-using-the-system)
8. [Tests](#8-tests)
9. [Limitations](#9-limitations)
10. [Troubleshooting](#10-troubleshooting)
11. [Git workflow](#11-git-workflow)
12. [Team and documents](#12-team-and-documents)

---

## 1. Scope

**Included**

- Landing page, sign in / register, three languages (English, Sinhala, Tamil)
- AI chat with saved history, clarification chips and optional voice input
- Personal checklists: tick items, progress bar, "Ask More", "How to fill" guides
- Public service, office and document information; public Q&A and contact form
- Plans, credits and usage (no online payments)
- Separate admin area: users, plans, feature switches, services, requirements, forms, offices,
  documents, allowed official websites, Q&A and messages

**Not included (this release)**

- Submitting applications to government systems, or payments
- Uploading and AI-checking of the user's own documents
- Reminders, timelines and notifications
- Native mobile apps

## 2. Technology

| Part | Technology |
|---|---|
| Frontend | Angular 22 (standalone components), TypeScript, SCSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL 16 |
| AI | Ollama + Llama 3.2, simple BM25 retrieval (RAG) over our own data |
| Auth | JWT (HS256) with bcrypt passwords, roles `citizen` and `admin` |

## 3. Project structure

```text
AthwelaLK/
├── README.md
├── docs/
│   └── PHOTOS_NEEDED.md              list of the 9 website photos
├── athwelalk-backend/
│   ├── run.py                        starts the API
│   ├── requirements.txt              Python packages
│   ├── .env.example                  copy to .env
│   ├── app/
│   │   ├── main.py                   app entry point
│   │   ├── config.py                 database settings
│   │   ├── i18n.py                   English / Sinhala / Tamil helper
│   │   ├── core/                     settings, security, errors, paging, dependencies
│   │   ├── db/                       engine and session
│   │   ├── models/                   database tables
│   │   ├── schemas/                  request and response shapes
│   │   ├── routers/                  API endpoints
│   │   └── services/                 chat, retrieval, checklist, fetch, usage, seed
│   ├── tests/                        52 automated tests
│   └── docs/                         API conventions, notes, user stories, sample SQL
└── athwelalk-frontend/
    ├── package.json, angular.json
    ├── public/images/                logos and photos
    └── src/
        ├── index.html, main.ts, styles.scss
        └── app/
            ├── core/                 API, auth, guards, config, models
            ├── layout/               header, footer
            ├── shared/               icons, photo component
            └── pages/                home, chat, checklists, qa, login, register, admin
```

## 4. Requirements

| Tool | Version | Check |
|---|---|---|
| Python | 3.12 or newer | `python --version` |
| Node.js and npm | Node 22 | `node --version` |
| PostgreSQL | 16 | `psql --version` |
| Ollama (optional) | latest | `ollama --version` |

## 5. Setup and run

### Step 1 - Create the database

In pgAdmin 4 (Query Tool) or `psql`, as the `postgres` user:

```sql
CREATE ROLE athwelalk_dev LOGIN PASSWORD 'choose_a_password';
CREATE DATABASE athwelalkdb OWNER athwelalk_dev ENCODING 'UTF8';
```

If the role already exists, skip the first line (or reset it with `ALTER ROLE athwelalk_dev PASSWORD '...';`).

### Step 2 - Start the backend

```bash
cd athwelalk-backend
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS / Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # macOS / Linux: cp .env.example .env
```

Edit `.env`: set `POSTGRES_PASSWORD`, a long random `SECRET_KEY`, and your own `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Then:

```bash
python run.py
```

- API: http://127.0.0.1:8000
- Interactive docs: http://127.0.0.1:8000/docs

On first start the tables are created and default data is added: plans, feature switches, the allowed official
websites and the admin account. With `SEED_SAMPLE_KNOWLEDGE=true` a few **unverified** sample services are also added.
Replace them with checked data before a demo.

### Step 3 - Start the website

In a second terminal:

```bash
cd athwelalk-frontend
npm install
npm start
```

Open http://localhost:4200. The site calls `http://127.0.0.1:8000/api/v1`
(change it in `src/app/core/config.ts`).

### Step 4 - Load the knowledge base

1. Sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`, then click **Admin** in the menu.
2. Open **Documents**, then press **Sync all enabled websites** (needs internet).
3. Review the documents and add services and requirements under **Services and forms**.

The knowledge base uses four official sources only: dmt.gov.lk, ird.gov.lk, gic.gov.lk, immigration.gov.lk.
This rule is for project documents; it is not shown on the public website.

### Step 5 - Add the photos

Add the 9 photos listed in `docs/PHOTOS_NEEDED.md` to `athwelalk-frontend/public/images/photos/`.
Until then the site shows a navy placeholder panel.

### Step 6 - AI model (recommended)

```bash
ollama pull llama3.2
```

Without Ollama the chat still answers from the database with a built-in writer.

### Production build

```bash
cd athwelalk-frontend
npm run build        # output: dist/athwelalk-frontend/browser
```

## 6. Configuration (.env)

File: `athwelalk-backend/.env` (never commit it).

| Variable | Purpose | Example / default |
|---|---|---|
| `DB_CONNECTION` | Database type | `postgresql` |
| `POSTGRES_DB` | Database name | `athwelalkdb` |
| `POSTGRES_USERNAME` | Database user | `athwelalk_dev` |
| `POSTGRES_PASSWORD` | Database password | (your password) |
| `DB_HOST` / `DB_PORT` | Database address | `127.0.0.1` / `5432` |
| `SECRET_KEY` | Token signing key | long random text |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | First administrator | `admin@athwelalk.lk` / change it |
| `OLLAMA_URL` / `OLLAMA_MODEL` | AI server and model | `http://127.0.0.1:11434` / `llama3.2` |
| `TRANSLATION_PROVIDER` | `auto`, `libretranslate`, `ollama`, `none` | `auto` |
| `SEED_SAMPLE_KNOWLEDGE` | Add unverified sample data | `true` or `false` |

## 7. Using the system

| Who | What |
|---|---|
| Visitor | Browse the landing page, Q&A and contact form |
| Citizen | Register, chat with Athwela AI, create and tick checklists |
| Administrator | Open **Admin** (also http://localhost:4200/admin) and manage all data |

- Credits: chat 1, live fetch 2, translation 1, download 0. When used up the chat shows the plan window
  (no payments; contact the admin).
- Menu order: Home, Chat with Athwela AI, Checklist, Q&A.
- Colours (logo): navy `#032458`, orange `#FB6204`, gold `#FFBC2A`, red `#DF4B25`, blue `#0068AB`.

## 8. Tests

```bash
cd athwelalk-backend
python -m pytest -q        # 52 tests, needs the PostgreSQL from .env

cd athwelalk-frontend
npm test
```

## 9. Limitations

- Sample knowledge is **not verified**. An administrator must check it against the official websites.
- Retrieval uses BM25 text ranking; there is no vector database.
- AI answers are guidance only and not official or legal advice. Speed depends on the computer running Ollama.
- Sinhala and Tamil quality depends on the translation provider; native speakers should review it.
- Syncing needs internet access and only reads the allowed websites.
- Voice input needs browser support, or a server speech engine (`requirements-voice.txt`).
- Not built yet: document upload and checking, reminders, notifications, payments, map pages for offices.
- Only the development setup is described here (no HTTPS, no hosting steps).

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `connection refused` at backend start | Start PostgreSQL; check `DB_PORT` and password in `.env` |
| Website says it cannot reach the server | Start the backend on port 8000 |
| `role "athwelalk_dev" already exists` | Skip the `CREATE ROLE` line |
| Sync says "not an allowed website" | The address is outside the allowed list (Admin > Documents) |
| Chat answers are plain and short | Ollama is not running; start it and pull `llama3.2` |
| Images missing | Add the photos from `docs/PHOTOS_NEEDED.md` |

## 11. Git workflow

```bash
git checkout main && git pull
git checkout -b feature/<your-part>
git add <your files>
git commit -m "feat(<area>): short message"
git push -u origin feature/<your-part>
```

Then open a pull request into `main` on GitHub. Do not commit `.env`, `node_modules`, `.venv`, `dist`, `.angular` or `storage`.
Each member's file list is in the separate `guides/` package.

## 12. Team and documents

| Member | Role |
|---|---|
| Siduja Perera | Project manager / Scrum master |
| Gayantha Hashan | Backend |
| Ameesha Randika | Frontend |
| Kasun Chamara | Database |
| Radeesha Sehanthi | Business analyst / QA |
| Amaya Senewirathna | UI/UX |
| Chamal Chathuranga | AI and Git |

More: `athwelalk-backend/docs/API_CONVENTIONS.md`, `athwelalk-backend/docs/PROJECT_NOTES.md`,
and the project documents (WBS, SRS, ER diagram, API documentation).
