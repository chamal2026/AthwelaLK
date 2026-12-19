"""AthwelaLK API - application entry point.

Run (from the project root):
    python run.py                                  <- easiest (also works with the PyCharm Run button)
    python -m uvicorn app.main:app --reload        <- same thing
Docs: http://127.0.0.1:8000/docs

This file only wires things together: CORS, the error format and the routers.
Endpoints live in app/routers/, response shapes in app/schemas/, and the API rules are in
docs/API_CONVENTIONS.md.

Languages: add ?lang=en | si | ta to the endpoints. A missing translation falls back to
English (see localized() in app/i18n.py).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.app_settings import app_settings
from app.core.errors import register_error_handlers
from app.db import SessionLocal, init_model
from app.models import ext_models  # noqa: F401  (registers the extra tables before init_model)
from app.routers import (
    admin_core, admin_kb, auth, chat, checklists, departments, documents, health, offices, public, qa,
    services, voice,
)
from app.services.seed import seed_defaults


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_model()          # CREATE TABLES from pg_models.py and ext_models.py
    with SessionLocal() as db:
        seed_defaults(db)  # plans, feature switches, allowed websites, first admin
    yield


app = FastAPI(title=app_settings.APP_NAME, version=app_settings.APP_VERSION, lifespan=lifespan)

# Let the Angular dev server (http://localhost:4200) call the API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

app.include_router(health.router)                     # /, /health, /health/db (no prefix)
for module in (services, departments, offices, auth, chat, checklists, documents, qa, public, voice,
               admin_core, admin_kb):
    app.include_router(module.router, prefix=app_settings.API_PREFIX)
