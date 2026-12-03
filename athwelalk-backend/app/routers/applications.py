"""PLANNED: a signed-in citizen's saved checklists and progress. Every route answers 501 for now."""
from fastapi import APIRouter, Path

from app.core.errors import not_implemented
from app.schemas.common import NOT_IMPLEMENTED
from app.schemas.planned import ApplicationCreate, ItemStatusUpdate

router = APIRouter(prefix="/applications", tags=["Applications (planned)"], responses=NOT_IMPLEMENTED)


@router.post("")
def create_application(body: ApplicationCreate):
    raise not_implemented("Saving a checklist")


@router.get("")
def my_applications():
    raise not_implemented("The list of my checklists")


@router.get("/{application_id}")
def get_application(application_id: int = Path(ge=1)):
    raise not_implemented("One saved checklist")


@router.patch("/{application_id}/items/{app_req_id}")
def update_item_status(body: ItemStatusUpdate, application_id: int = Path(ge=1), app_req_id: int = Path(ge=1)):
    raise not_implemented("Updating a checklist item")
