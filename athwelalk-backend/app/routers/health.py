"""Health checks (SCRUM-41). These are outside /api/v1 so a monitor can always reach them."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.app_settings import app_settings
from app.db import db_connection

router = APIRouter(tags=["Health"])


@router.get("/")
def home():
    return {"message": "AthwelaLK API running"}


@router.get("/health")
def health(db: Session = Depends(db_connection)):
    """Basic health check: is the API up, and can it reach the database?"""
    try:
        db.execute(text("SELECT 1"))
        database = "up"
    except Exception:  # noqa: BLE001
        database = "down"
    body = {
        "status": "ok" if database == "up" else "degraded",
        "app": app_settings.APP_NAME,
        "version": app_settings.APP_VERSION,
        "database": database,
    }
    return JSONResponse(body, status_code=200 if database == "up" else 503)


@router.get("/health/db")
def health_db(db: Session = Depends(db_connection)):
    """Proves the API can reach PostgreSQL."""
    try:
        version = db.execute(text("SELECT version()")).scalar_one()
        database = db.execute(text("SELECT current_database()")).scalar_one()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc.__class__.__name__}")
    return {"status": "ok", "database": database, "server": version}
