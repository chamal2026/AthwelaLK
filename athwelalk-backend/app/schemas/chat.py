"""Chat shapes."""
from pydantic import model_validator, BaseModel, ConfigDict, Field

from app.i18n import Lang
from app.schemas.auth import UsageOut
from app.schemas.common import UtcDatetime


class SourceOut(BaseModel):
    kind: str                       # official | form | document
    title: str
    url: str | None = None
    document_id: int | None = None
    download_url: str | None = None
    size_bytes: int | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    message_id: int
    role: str
    content: str
    sources: list[SourceOut] = []
    suggestions: list[str] = []
    ai_mode: str | None = None          # ollama or fallback (assistant messages)
    created_at: UtcDatetime

    @model_validator(mode="before")
    @classmethod
    def _read_mode(cls, data):
        if hasattr(data, "meta"):
            return {k: getattr(data, k) for k in ("message_id", "role", "content", "sources", "suggestions", "created_at")} | {"ai_mode": (data.meta or {}).get("ai_mode")}
        return data


class ConversationSummary(BaseModel):
    conversation_id: int
    title: str
    language: str
    preview: str | None = None
    checklist_id: int | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageOut]


class NewMessage(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    language_hint: Lang | None = None      # what the voice input heard, if the user spoke
    conversation_id: int | None = None     # used by POST /chat/messages to continue a chat


class SendResult(BaseModel):
    conversation: ConversationSummary
    user_message: MessageOut
    assistant_message: MessageOut
    usage: UsageOut


class RenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
