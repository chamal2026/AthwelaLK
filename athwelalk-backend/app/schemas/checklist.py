"""Checklist shapes."""
from pydantic import BaseModel, Field

from app.schemas.common import UtcDatetime


class ProgressOut(BaseModel):
    total: int
    done: int
    left: int
    percent: int


class ChecklistItemOut(BaseModel):
    item_id: int
    sort_order: int
    text: str
    where_to_get: str | None
    form_url: str | None
    document_id: int | None
    download_url: str | None
    has_guide: bool
    is_done: bool


class ChecklistSummary(BaseModel):
    checklist_id: int
    title: str
    status: str                      # todo | done
    conversation_id: int | None
    progress: ProgressOut
    created_at: UtcDatetime
    updated_at: UtcDatetime
    completed_at: UtcDatetime | None


class ChecklistDetail(ChecklistSummary):
    summary: str | None
    items: list[ChecklistItemOut]


class ChecklistUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ItemUpdate(BaseModel):
    is_done: bool


class GuideOut(BaseModel):
    title: str
    steps: list[str]
    note: str
