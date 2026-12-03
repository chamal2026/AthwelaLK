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

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, joinedload

from app.core.app_settings import app_settings
from app.core.errors import register_error_handlers
from app.db import db_connection, init_model
from app.i18n import Lang, localized
from app.models.pg_models import Service, ServiceRequirement
from app.routers import health


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_model()          # CREATE TABLES from pg_models.py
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


# --- The two example endpoints from the database demo, unchanged for now. ---
# Part 3 replaces them with the real versions under /api/v1.

@app.get("/services")
def list_services(lang: Lang = Query("en"), db: Session = Depends(db_connection)):
    """Example read: all services with their department and verification date."""
    services = (
        db.query(Service)
        .options(joinedload(Service.department))      # one query instead of one per service
        .order_by(Service.service_name)
        .all()
    )
    return [
        {
            "service_id": s.service_id,
            "service_name": localized(s, "service_name", lang),
            "department": localized(s.department, "department_name", lang),
            "official_source_url": s.official_source_url,
            "last_verified_date": s.last_verified_date,
        }
        for s in services
    ]


@app.get("/services/{service_id}/checklist")
def service_checklist(
    service_id: int,
    scenario: str = "general",
    lang: Lang = Query("en"),
    db: Session = Depends(db_connection),
):
    """Example join: the requirement list for a service in one scenario (e.g. first_time)."""
    rows = (
        db.query(ServiceRequirement)
        .options(joinedload(ServiceRequirement.requirement))
        .filter(ServiceRequirement.service_id == service_id, ServiceRequirement.scenario == scenario)
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No requirements found for this service/scenario")
    return [
        {
            "title": localized(r.requirement, "title", lang),
            "description": localized(r.requirement, "description", lang),
            "how_to_obtain": localized(r.requirement, "how_to_obtain", lang),
            "is_mandatory": r.is_mandatory,
        }
        for r in rows
    ]
