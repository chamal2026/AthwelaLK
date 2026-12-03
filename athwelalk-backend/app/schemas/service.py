"""Response shapes for services, their forms and their checklist items."""
from datetime import date

from pydantic import BaseModel


class DepartmentBrief(BaseModel):
    department_id: int
    department_name: str


class FormOut(BaseModel):
    form_id: int
    form_name: str
    form_url: str


class ServiceSummary(BaseModel):
    service_id: int
    service_name: str
    description: str | None
    department: DepartmentBrief
    processing_days: int | None
    official_source_url: str | None
    last_verified_date: date | None


class ServiceDetail(ServiceSummary):
    scenarios: list[str]          # e.g. ["first_time", "lost_or_damaged", "renewal"]
    forms: list[FormOut]


class ChecklistItem(BaseModel):
    service_requirement_id: int
    requirement_id: int
    title: str
    description: str | None
    how_to_obtain: str | None
    official_source_url: str | None
    last_verified_date: date | None
    is_mandatory: bool


class ChecklistResponse(BaseModel):
    service_id: int
    service_name: str
    scenario: str
    items: list[ChecklistItem]
    total: int
