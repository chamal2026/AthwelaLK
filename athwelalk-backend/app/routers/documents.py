"""Public documents: the list and the download link used in the chat."""
from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select

from app.core.deps import DbSession, feature_required
from app.core.errors import not_found
from app.core.pagination import PageParams
from app.models.ext_models import GovDocument
from app.schemas.common import NOT_FOUND, ListResponse
from app.schemas.document import DocumentOut
from app.services import gov_fetch

router = APIRouter(prefix="/documents", tags=["Documents"], dependencies=[Depends(feature_required("doc_download"))])


def doc_out(d: GovDocument) -> DocumentOut:
    return DocumentOut(
        document_id=d.document_id, title=d.title, description=d.description, category=d.category,
        source_name=d.source_name, source_url=d.source_url, has_file=bool(d.file_path),
        download_url=f"/api/v1/documents/{d.document_id}/download" if d.file_path else None,
        mime_type=d.mime_type, size_bytes=d.size_bytes, service_id=d.service_id,
        last_verified_date=d.last_verified_date, fetched_at=d.fetched_at)


@router.get("", response_model=ListResponse[DocumentOut])
def list_documents(db: DbSession, page: PageParams = Depends(), q: str | None = Query(None, max_length=100),
                   service_id: int | None = Query(None, ge=1)):
    stmt = select(GovDocument).where(GovDocument.is_published.is_(True))
    if q:
        stmt = stmt.where(or_(GovDocument.title.icontains(q, autoescape=True),
                              GovDocument.description.icontains(q, autoescape=True)))
    if service_id:
        stmt = stmt.where(GovDocument.service_id == service_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(GovDocument.title).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[doc_out(d) for d in rows], total=total)


@router.get("/{document_id}/download", responses=NOT_FOUND)
def download(db: DbSession, document_id: int = Path(ge=1)):
    doc = db.get(GovDocument, document_id)
    path = gov_fetch.file_path(doc) if doc and doc.is_published else None
    if path is None:
        raise not_found("document_not_found", "This document is not available to download.")
    return FileResponse(path, media_type=doc.mime_type or "application/octet-stream", filename=doc.file_name or path.name)
