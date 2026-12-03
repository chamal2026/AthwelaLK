"""Public office finder: offices by district, department or the service they handle (FR09)."""
from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.core.pagination import PageParams
from app.db import db_connection
from app.i18n import Lang, localized
from app.models.pg_models import Office, Service
from app.schemas.common import NOT_FOUND, ListResponse
from app.schemas.office import OfficeOut

router = APIRouter(tags=["Offices"])


def _out(office: Office, lang: str) -> OfficeOut:
    lat = float(office.latitude) if office.latitude is not None else None
    lng = float(office.longitude) if office.longitude is not None else None
    return OfficeOut(
        office_id=office.office_id,
        department_id=office.department_id,
        office_name=localized(office, "office_name", lang),
        address=localized(office, "address", lang),
        district=office.district,
        latitude=lat,
        longitude=lng,
        maps_url=f"https://www.google.com/maps?q={lat},{lng}" if lat is not None and lng is not None else None,
        opening_hours=office.opening_hours,
        phone=office.phone,
    )


@router.get("/offices", response_model=ListResponse[OfficeOut])
def list_offices(
    lang: Lang = Query("en"),
    district: str | None = Query(None, max_length=50, description="Exact district name, e.g. Colombo"),
    department_id: int | None = Query(None, ge=1),
    service_id: int | None = Query(None, ge=1, description="Only offices that handle this service"),
    page: PageParams = Depends(),
    db: Session = Depends(db_connection),
):
    stmt = select(Office)
    if district:
        stmt = stmt.where(func.lower(Office.district) == district.lower())
    if department_id:
        stmt = stmt.where(Office.department_id == department_id)
    if service_id:
        stmt = stmt.where(Office.services.any(Service.service_id == service_id))

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.order_by(Office.district, Office.office_name, Office.office_id)
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return ListResponse(items=[_out(o, lang) for o in rows], total=total)


@router.get("/offices/{office_id}", response_model=OfficeOut, responses=NOT_FOUND)
def get_office(
    office_id: int = Path(ge=1),
    lang: Lang = Query("en"),
    db: Session = Depends(db_connection),
):
    office = db.get(Office, office_id)
    if office is None:
        raise not_found("office_not_found", f"Office {office_id} was not found.")
    return _out(office, lang)
