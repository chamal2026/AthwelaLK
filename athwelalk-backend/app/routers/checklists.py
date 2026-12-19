"""A user's checklists: To do / Done lists, ticking items, 'How to fill' guides."""
from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, feature_required
from app.core.errors import ApiError, not_found
from app.core.timeutil import utcnow
from app.models.ext_models import Checklist, ChecklistItem
from app.schemas.checklist import (
    ChecklistDetail, ChecklistItemOut, ChecklistSummary, ChecklistUpdate, GuideOut, ItemUpdate, ProgressOut,
)
from app.schemas.common import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ListResponse, Message
from app.services import checklist_service as svc

router = APIRouter(prefix="/checklists", tags=["Checklists"], responses={**UNAUTHORIZED, **FORBIDDEN},
                   dependencies=[Depends(feature_required("checklists"))])


def get_owned(db, user, checklist_id: int) -> Checklist:
    cl = db.get(Checklist, checklist_id)
    if cl is None or cl.user_id != user.user_id:
        raise not_found("checklist_not_found", "This checklist was not found.")
    return cl


def summary_out(cl: Checklist) -> ChecklistSummary:
    return ChecklistSummary(
        checklist_id=cl.checklist_id, title=cl.title, status=cl.status, conversation_id=cl.conversation_id,
        progress=ProgressOut(**svc.progress(cl)), created_at=cl.created_at, updated_at=cl.updated_at,
        completed_at=cl.completed_at)


def item_out(item: ChecklistItem) -> ChecklistItemOut:
    doc = item.document
    download = f"/api/v1/documents/{doc.document_id}/download" if doc is not None and doc.file_path else None
    return ChecklistItemOut(
        item_id=item.item_id, sort_order=item.sort_order, text=item.text, where_to_get=item.where_to_get,
        form_url=item.form_url, document_id=item.document_id, download_url=download,
        has_guide=bool(item.fill_guide), is_done=item.is_done)


def detail_out(db, cl: Checklist) -> ChecklistDetail:
    return ChecklistDetail(**summary_out(cl).model_dump(), summary=cl.summary, items=[item_out(i) for i in cl.items])


@router.get("", response_model=ListResponse[ChecklistSummary])
def list_checklists(user: CurrentUser, db: DbSession, status: str | None = Query(None, pattern="^(todo|done)$")):
    stmt = select(Checklist).where(Checklist.user_id == user.user_id)
    if status:
        stmt = stmt.where(Checklist.status == status)
    rows = db.scalars(stmt.order_by(Checklist.updated_at.desc(), Checklist.checklist_id.desc())).all()
    return ListResponse(items=[summary_out(c) for c in rows], total=len(rows))


@router.get("/{checklist_id}", response_model=ChecklistDetail, responses=NOT_FOUND)
def get_checklist(user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1)):
    return detail_out(db, get_owned(db, user, checklist_id))


@router.patch("/{checklist_id}", response_model=ChecklistDetail, responses=NOT_FOUND)
def rename_checklist(body: ChecklistUpdate, user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1)):
    cl = get_owned(db, user, checklist_id)
    cl.title, cl.updated_at = body.title.strip(), utcnow()
    db.commit()
    return detail_out(db, cl)


@router.delete("/{checklist_id}", response_model=Message, responses=NOT_FOUND)
def delete_checklist(user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1)):
    cl = get_owned(db, user, checklist_id)
    db.delete(cl)
    db.commit()
    return Message(message="Checklist deleted.")


@router.patch("/{checklist_id}/items/{item_id}", response_model=ChecklistDetail, responses=NOT_FOUND)
def tick_item(body: ItemUpdate, user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1), item_id: int = Path(ge=1)):
    cl = get_owned(db, user, checklist_id)
    item = next((i for i in cl.items if i.item_id == item_id), None)
    if item is None:
        raise not_found("item_not_found", "This checklist item was not found.")
    item.is_done = body.is_done
    cl.updated_at = utcnow()
    if cl.status == "done" and not body.is_done:
        cl.status, cl.completed_at = "todo", None          # unticking an item reopens the checklist
    db.commit()
    return detail_out(db, cl)


@router.post("/{checklist_id}/done", response_model=ChecklistDetail, responses=NOT_FOUND)
def mark_done(user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1)):
    cl = get_owned(db, user, checklist_id)
    if any(not i.is_done for i in cl.items):
        raise ApiError(400, "checklist_incomplete", "Tick every item before marking the checklist as done.")
    cl.status, cl.completed_at, cl.updated_at = "done", utcnow(), utcnow()
    db.commit()
    return detail_out(db, cl)


@router.post("/{checklist_id}/reopen", response_model=ChecklistDetail, responses=NOT_FOUND)
def reopen(user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1)):
    cl = get_owned(db, user, checklist_id)
    cl.status, cl.completed_at, cl.updated_at = "todo", None, utcnow()
    db.commit()
    return detail_out(db, cl)


@router.get("/{checklist_id}/items/{item_id}/guide", response_model=GuideOut, responses=NOT_FOUND)
def how_to_fill(user: CurrentUser, db: DbSession, checklist_id: int = Path(ge=1), item_id: int = Path(ge=1)):
    """The 'How to fill' button."""
    cl = get_owned(db, user, checklist_id)
    item = next((i for i in cl.items if i.item_id == item_id), None)
    if item is None or not item.fill_guide:
        raise not_found("guide_not_found", "There is no filling guide for this item.")
    steps = [line.strip() for line in item.fill_guide.splitlines() if line.strip()]
    note = next((s for s in steps if s.lower().startswith(("always", "tip:"))), "")
    body = [s for s in steps if s != note]
    return GuideOut(title=item.text, steps=body, note=note)
