"""Request bodies for the endpoints that are planned but not built yet.

They are written now so the Angular team can see the agreed shape in /docs and build against it.
When an endpoint is built for real, keep its request body as it is here, or tell the frontend.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.i18n import Lang

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
SCENARIO_PATTERN = "^[a-z][a-z0-9_]*$"


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(max_length=250, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=72)
    language: Lang = "en"


class LoginRequest(BaseModel):
    email: str = Field(max_length=250, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=72)


class ApplicationCreate(BaseModel):
    service_id: int = Field(ge=1)
    scenario: str = Field("general", max_length=50, pattern=SCENARIO_PATTERN)
    target_date: date | None = None


class ItemStatusUpdate(BaseModel):
    status: Literal["pending", "in_progress", "completed", "not_applicable"]


class IdentifyServiceRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500, description="What the citizen wants to do, in their own words")
    language: Lang = "en"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    service_id: int | None = Field(None, ge=1)
    language: Lang = "en"
