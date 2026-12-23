"""Q&A and contact shapes."""
from pydantic import BaseModel, Field

from app.schemas.auth import EMAIL_PATTERN
from app.schemas.common import UtcDatetime


class QuestionOut(BaseModel):
    question_id: int
    author_name: str
    question: str
    answer: str | None
    answered_at: UtcDatetime | None
    created_at: UtcDatetime


class QuestionCreate(BaseModel):
    question: str = Field(min_length=10, max_length=1000)
    author_name: str | None = Field(None, min_length=1, max_length=100)


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=250, pattern=EMAIL_PATTERN)
    message: str = Field(min_length=5, max_length=2000)


class PublicStats(BaseModel):
    members: int
    conversations: int
    checklists: int
    documents: int
    services: int


class FeatureOut(BaseModel):
    key: str
    label: str
    is_enabled: bool
