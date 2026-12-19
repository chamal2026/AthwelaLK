"""Shapes for the administrator API."""
from datetime import date

from pydantic import BaseModel, Field

from app.i18n import Lang
from app.schemas.common import UtcDatetime


class PlanBody(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = None
    monthly_credits: int = Field(ge=0, le=1_000_000)
    daily_message_limit: int = Field(ge=0, le=100_000)
    data_limit_mb: int = Field(ge=0, le=1_000_000)
    price_label: str = Field("Free", max_length=50)
    is_default: bool = False


class PlanOut(PlanBody):
    plan_id: int
    users: int = 0


class UserRow(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str
    plan: str | None
    is_blocked: bool
    credits_used: int
    credits_limit: int
    data_used_bytes: int
    conversations: int
    last_active_at: UtcDatetime | None
    created_at: UtcDatetime


class AdminConversationRow(BaseModel):
    conversation_id: int
    title: str
    messages: int
    updated_at: UtcDatetime


class UserDetail(UserRow):
    plan_id: int | None
    credits_override: int | None
    daily_limit_override: int | None
    data_limit_mb_override: int | None
    daily_limit: int
    data_limit_bytes: int
    messages_today: int
    admin_note: str | None
    checklists: int
    conversation_list: list[AdminConversationRow]


class UserPatch(BaseModel):
    """Only the fields that are sent are changed. Send null to clear an override."""
    plan_id: int | None = None
    is_blocked: bool | None = None
    role: str | None = Field(None, pattern="^(citizen|admin)$")
    credits_override: int | None = Field(None, ge=0)
    daily_limit_override: int | None = Field(None, ge=0)
    data_limit_mb_override: int | None = Field(None, ge=0)
    admin_note: str | None = Field(None, max_length=1000)


class FeaturePatch(BaseModel):
    is_enabled: bool


class FeatureAdmin(BaseModel):
    key: str
    label: str
    description: str | None
    is_enabled: bool
    updated_at: UtcDatetime


class SourceBody(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    domain: str = Field(min_length=3, max_length=150, pattern=r"^[a-z0-9.-]+\.[a-z]{2,}$")
    start_url: str | None = Field(None, max_length=500)
    is_enabled: bool = True


class SourceOut(SourceBody):
    source_id: int
    last_synced_at: UtcDatetime | None = None
    last_sync_note: str | None = None


class SyncResult(BaseModel):
    source: str
    page: bool
    added: int
    skipped: int
    errors: list[str]


class QAAnswer(BaseModel):
    answer: str | None = Field(None, max_length=3000)
    is_visible: bool | None = None


class QAAdminRow(BaseModel):
    question_id: int
    author_name: str
    question: str
    answer: str | None
    is_visible: bool
    created_at: UtcDatetime
    answered_at: UtcDatetime | None


class ContactRow(BaseModel):
    contact_id: int
    name: str
    email: str
    message: str
    is_read: bool
    created_at: UtcDatetime


class DashboardOut(BaseModel):
    users: int
    new_users_7d: int
    blocked_users: int
    conversations: int
    messages: int
    checklists_todo: int
    checklists_done: int
    documents: int
    questions_unanswered: int
    contact_unread: int
    credits_used_month: int
    data_used_month_bytes: int
    answers_by_ai: int
    answers_by_fallback: int
    ollama_online: bool
    translation_provider: str
    top_services: list[dict]


# KNOWLEDGE BASE

class DepartmentBody(BaseModel):
    department_name: str = Field(min_length=1, max_length=150)
    department_name_si: str | None = None
    department_name_ta: str | None = None
    website: str | None = Field(None, max_length=255)
    phone: str | None = Field(None, max_length=30)
    email: str | None = Field(None, max_length=150)


class DepartmentAdmin(DepartmentBody):
    department_id: int


class ServiceBody(BaseModel):
    department_id: int = Field(ge=1)
    service_name: str = Field(min_length=1, max_length=150)
    service_name_si: str | None = None
    service_name_ta: str | None = None
    description: str | None = None
    processing_days: int | None = Field(None, ge=0)
    official_source_url: str | None = Field(None, max_length=255)
    last_verified_date: date | None = None


class RequirementBody(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    title_si: str | None = None
    title_ta: str | None = None
    description: str | None = None
    how_to_obtain: str | None = None
    official_source_url: str | None = Field(None, max_length=255)
    last_verified_date: date | None = None
    scenario: str = Field("general", pattern="^[a-z][a-z0-9_]*$", max_length=50)
    is_mandatory: bool = True


class RequirementAdmin(RequirementBody):
    service_requirement_id: int
    requirement_id: int


class FormBody(BaseModel):
    form_name: str = Field(min_length=1, max_length=150)
    form_name_si: str | None = None
    form_name_ta: str | None = None
    form_url: str = Field(min_length=1, max_length=255)


class FormAdmin(FormBody):
    form_id: int
    has_guide: bool = False


class GuideBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    steps: str = Field(min_length=1)
    tips: str | None = None


class ServiceAdmin(ServiceBody):
    service_id: int
    department_name: str


class ServiceAdminDetail(ServiceAdmin):
    requirements: list[RequirementAdmin]
    forms: list[FormAdmin]


class OfficeBody(BaseModel):
    department_id: int = Field(ge=1)
    office_name: str = Field(min_length=1, max_length=150)
    office_name_si: str | None = None
    office_name_ta: str | None = None
    address: str | None = Field(None, max_length=255)
    district: str | None = Field(None, max_length=50)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    opening_hours: str | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    service_ids: list[int] = []


class OfficeAdmin(OfficeBody):
    office_id: int


class DocumentAdmin(BaseModel):
    document_id: int
    title: str
    description: str | None
    category: str | None
    source_name: str | None
    source_url: str | None
    file_name: str | None
    has_file: bool
    mime_type: str | None
    size_bytes: int
    service_id: int | None
    is_published: bool
    last_verified_date: date | None
    fetched_at: UtcDatetime | None
    refresh_hours: int | None
    text_length: int
    created_at: UtcDatetime


class DocumentPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(None, max_length=60)
    is_published: bool | None = None
    service_id: int | None = None
    refresh_hours: int | None = Field(None, ge=1, le=24 * 365)
    last_verified_date: date | None = None


class FetchRequest(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    title: str | None = Field(None, max_length=200)
    description: str | None = None
    category: str | None = Field(None, max_length=60)
    service_id: int | None = Field(None, ge=1)
    refresh_hours: int | None = Field(None, ge=1, le=24 * 365)


class DiscoverRequest(BaseModel):
    url: str = Field(min_length=8, max_length=500)


class DiscoveredLink(BaseModel):
    title: str
    url: str
    file_name: str
