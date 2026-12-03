"""Public list of government departments."""
from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.core.pagination import PageParams
from app.db import db_connection
from app.i18n import Lang, localized
from app.models.pg_models import Department
from app.schemas.common import NOT_FOUND, ListResponse
from app.schemas.department import DepartmentOut

router = APIRouter(tags=["Departments"])


def _out(dept: Department, lang: str) -> DepartmentOut:
    return DepartmentOut(
        department_id=dept.department_id,
        department_name=localized(dept, "department_name", lang),
        website=dept.website,
        phone=dept.phone,
        email=dept.email,
    )


@router.get("/departments", response_model=ListResponse[DepartmentOut])
def list_departments(
    lang: Lang = Query("en"),
    page: PageParams = Depends(),
    db: Session = Depends(db_connection),
):
    total = db.scalar(select(func.count()).select_from(Department))
    rows = db.scalars(
        select(Department).order_by(Department.department_name).limit(page.limit).offset(page.offset)
    ).all()
    return ListResponse(items=[_out(d, lang) for d in rows], total=total)


@router.get("/departments/{department_id}", response_model=DepartmentOut, responses=NOT_FOUND)
def get_department(
    department_id: int = Path(ge=1),
    lang: Lang = Query("en"),
    db: Session = Depends(db_connection),
):
    dept = db.get(Department, department_id)
    if dept is None:
        raise not_found("department_not_found", f"Department {department_id} was not found.")
    return _out(dept, lang)
