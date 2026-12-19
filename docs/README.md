# AthwelaLK

An AI-powered web application that helps people in Sri Lanka find the documents, forms and steps for government services,
turns an answer into a trackable checklist, and keeps their chats.

## Technology Stack

- **Frontend:** Angular 22 (standalone components), TypeScript, SCSS
- **Backend:** Python, FastAPI, SQLAlchemy, PostgreSQL
- **AI:** Ollama + Llama 3.2 with simple retrieval (RAG) over our own data

## Features

Landing page with member counter, AI chat with saved history and voice input, checklists (To do / Done, progress,
Ask More, How to fill), Q&A page, sign in / register, and an admin area (users and usage, plans and limits, feature
locks, services and offices, documents, allowed websites, Q&A and messages).

## Project Structure

```text
AthwelaLK/
├── athwelalk-backend/   FastAPI app (app/), tests (tests/), docs (docs/)
├── athwelalk-frontend/  Angular app (src/app/)
└── README.md
```

## Run it - full instructions

### What you need installed

| Tool | Version | Check with |
|---|---|---|
| Python | 3.12 or newer | `python --version` |
| Node.js + npm | Node 22 | `node --version` |
| PostgreSQL | 16 | `psql --version` |
| Ollama (optional, for the AI writer) | latest | `ollama --version` |

### Step 1 - Create the database

Open `psql` (or pgAdmin 4 query tool) as the `postgres` user and run:

```sql
CREATE ROLE athwelalk_dev LOGIN PASSWORD 'choose_a_password';
CREATE DATABASE athwelalkdb OWNER athwelalk_dev ENCODING 'UTF8';
```

### Step 2 - Start the backend

```bash
cd athwelalk-backend
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env             # macOS/Linux: cp .env.example .env
```

Open `.env` and set `POSTGRES_PASSWORD` (the password from step 1), a long random `SECRET_KEY`, and your own
`ADMIN_EMAIL` / `ADMIN_PASSWORD`. Then:

```bash
python run.py                      # API: http://127.0.0.1:8000   Docs: http://127.0.0.1:8000/docs
```

On first start the tables are created automatically, plus: three plans, the feature switches, the four official data
sources and the admin account. With `SEED_SAMPLE_KNOWLEDGE=true` a few *unverified* sample services (driving licence,
TIN, passport) are added so the chat has something to answer with - **replace them with checked data** before a demo.

### Step 3 - Start the website

Open a second terminal:

```bash
cd athwelalk-frontend
npm install
npm start                          # http://localhost:4200
```

The website talks to `http://127.0.0.1:8000/api/v1` (change it in `src/app/core/config.ts`, or set `window.ATHWELA_API`).

### Step 4 - Fill the knowledge base from the four official sources

1. Sign in at http://localhost:4200/sign-in with the `ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env`, then open **Admin > Documents**.
2. In **Allowed official websites** press **Sync all enabled websites** (or **Sync now** on one row). The system reads each
   start page, saves a searchable copy, and downloads the PDF/Word/Excel files that page links to.
3. Check the documents list, hide anything wrong, and add services/requirements under **Admin > Services** so the chat can
   build checklists from checked data.

The system retrieves data only from these four websites (dmt.gov.lk, ird.gov.lk, gic.gov.lk, immigration.gov.lk).
This is a project-document detail: it is **not** mentioned on the public website. Your computer needs internet access for Sync.

### Step 5 - Add the photographs

The pages are built for real Sri Lankan photos. Add them as described in `docs/PHOTOS_NEEDED.md` (9 files in
`athwelalk-frontend/public/images/photos/`). Without them the site shows a navy panel with the emblem.

### Step 6 - AI model (optional but recommended)

Install [Ollama](https://ollama.com), then run `ollama pull llama3.2`. Without it the chat still answers from the
database using a built-in writer. Sinhala/Tamil answers and voice details: `athwelalk-backend/docs/PROJECT_NOTES.md`.

### Production build of the website

```bash
cd athwelalk-frontend
npm run build                      # output: dist/athwelalk-frontend/browser  (serve it with any static server)
```

### Common problems

- `connection refused` when starting the backend: PostgreSQL is not running, or `DB_PORT` / password in `.env` is wrong.
- The website shows "could not reach the server": the backend is not running on port 8000.
- Sync reports "not an allowed website": the page you typed is outside the four domains; add it under Allowed websites.
- Upgrading an existing database: just start the backend again. The new `start_url` / `last_synced_at` columns are added
  automatically and the old default sources (gov.lk, drp.gov.lk, rgd.gov.lk) are removed.

## Admin area

The admin area is a separate screen with its own top bar (logo + admin tabs). Sign in on the normal sign-in page with the
`ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env`; an **Admin** link then appears in the main menu and opens the admin area in a new tab
(or go straight to http://localhost:4200/admin). Normal users cannot open it.

## Plans window (chat page)

In the chat sidebar the plan name is a button. It opens a small window listing the packages configured by the admin
(Admin > Plans and features) and explains how to ask for a plan change. There is no payment system behind it.

## Icons

All icons are thin line icons (same style as the reference sheet) in `src/app/shared/icon.ts`, used as `<app-icon name="home" />`.
They take the colour of the surrounding text, so they follow the navy / orange theme. To add one, add its path to the `PATHS` list.

## Look and feel

Colours come from the logo: navy `#032458`, orange `#FB6204` (buttons use a deeper `#CC4A00` so white text stays readable),
gold `#FFBC2A`, emblem red `#DF4B25`, ring blue `#0068AB`. All tokens are at the top of `athwelalk-frontend/src/styles.scss`.
Logo files: `public/images/logo-mark.png` (emblem; header-less places such as sign-in, chat, hero) and
`logo-word.png` / `logo-word-white.png` (word logo; header and footer).

## Tests

```bash
cd athwelalk-backend && python -m pytest -q          # 52 tests (needs the PostgreSQL from .env)
cd athwelalk-frontend && npm test
```

More: `athwelalk-backend/docs/API_CONVENTIONS.md`, `athwelalk-backend/docs/PROJECT_NOTES.md`.

