"""AthwelaLK backend - database connection demo.

Shows how FastAPI talks to PostgreSQL. The real API endpoints will be written
by the backend team using the same pattern (Depends(db_connection)).

Run (from the project root):
    python run.py                                  <- easiest (also works with the PyCharm Run button)
    python -m uvicorn app.main:app --reload        <- same thing
Docs: http://127.0.0.1:8000/docs

Languages: add ?lang=en | si | ta to the example endpoints. A missing
translation falls back to English (see localized()).
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.db import db_connection, init_model
from app.i18n import Lang, localized
from app.models.pg_models import Service, ServiceRequirement

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_model()          # CREATE TABLES from pg_models.py
    yield


app = FastAPI(title="AthwelaLK API (database demo)", lifespan=lifespan)


@app.get("/")
def home():
    return {"message": "AthwelaLK API running"}


@app.get("/health/db")
def health_db(db: Session = Depends(db_connection)):
    """Proves the API can reach PostgreSQL."""
    try:
        version = db.execute(text("SELECT version()")).scalar_one()
        database = db.execute(text("SELECT current_database()")).scalar_one()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc.__class__.__name__}")
    return {"status": "ok", "database": database, "server": version}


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
