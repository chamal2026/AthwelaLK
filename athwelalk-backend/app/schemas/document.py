"""Document shapes."""
from datetime import date

from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class DocumentOut(BaseModel):
    document_id: int
    title: str
    description: str | None
    category: str | None
    source_name: str | None
    source_url: str | None
    has_file: bool
    download_url: str | None
    mime_type: str | None
    size_bytes: int
    service_id: int | None
    last_verified_date: date | None
    fetched_at: UtcDatetime | None
