"""AthwelaLK API - application entry point."""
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
    init_model()
    with SessionLocal() as db:
        seed_defaults(db)
    yield


app = FastAPI(title=app_settings.APP_NAME, version=app_settings.APP_VERSION, lifespan=lifespan)

# Allow the Angular app (CORS)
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
