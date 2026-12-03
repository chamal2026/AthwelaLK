"""Public service catalogue: search services, read one service, get its checklist.

No sign-in is needed for these (FR: guests can browse). Text comes back in the language
asked for with ?lang=en|si|ta; a missing translation falls back to English (app/i18n.py).
"""
from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import not_found
from app.core.pagination import PageParams
from app.db import db_connection
from app.i18n import Lang, localized
from app.models.pg_models import Service, ServiceRequirement
from app.schemas.common import NOT_FOUND, ListResponse
from app.schemas.service import (
    ChecklistItem,
    ChecklistResponse,
    DepartmentBrief,
    FormOut,
    ServiceDetail,
    ServiceSummary,
)

router = APIRouter(tags=["Services"])

SCENARIO_PATTERN = "^[a-z][a-z0-9_]*$"      # same rule as the database check constraint


def _department(service: Service, lang: str) -> DepartmentBrief:
    dept = service.department
    return DepartmentBrief(
        department_id=dept.department_id,
        department_name=localized(dept, "department_name", lang),
    )


def _summary(service: Service, lang: str) -> dict:
    return {
        "service_id": service.service_id,
        "service_name": localized(service, "service_name", lang),
        "description": localized(service, "description", lang),
        "department": _department(service, lang),
        "processing_days": service.processing_days,
        "official_source_url": service.official_source_url,
        "last_verified_date": service.last_verified_date,
    }


def _get_service_or_404(db: Session, service_id: int, *options) -> Service:
    service = db.get(Service, service_id, options=list(options))
    if service is None:
        raise not_found("service_not_found", f"Service {service_id} was not found.")
    return service


@router.get("/services", response_model=ListResponse[ServiceSummary])
def list_services(
    lang: Lang = Query("en"),
    q: str | None = Query(None, min_length=1, max_length=100, description="Search in the service name"),
    department_id: int | None = Query(None, ge=1),
    page: PageParams = Depends(),
    db: Session = Depends(db_connection),
):
    """Search and list services (FR01, FR02)."""
    stmt = select(Service)
    if q:
        stmt = stmt.where(
            or_(
                Service.service_name.icontains(q, autoescape=True),
                Service.service_name_si.icontains(q, autoescape=True),
                Service.service_name_ta.icontains(q, autoescape=True),
            )
        )
    if department_id:
        stmt = stmt.where(Service.department_id == department_id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.options(joinedload(Service.department))
        .order_by(Service.service_name, Service.service_id)
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return ListResponse(items=[ServiceSummary(**_summary(s, lang)) for s in rows], total=total)


@router.get("/services/{service_id}", response_model=ServiceDetail, responses=NOT_FOUND)
def get_service(
    service_id: int = Path(ge=1),
    lang: Lang = Query("en"),
    db: Session = Depends(db_connection),
):
    """One service with its scenarios and official forms."""
    service = _get_service_or_404(
        db, service_id, joinedload(Service.department), selectinload(Service.forms)
    )
    scenarios = db.scalars(
        select(ServiceRequirement.scenario)
        .where(ServiceRequirement.service_id == service_id)
        .distinct()
        .order_by(ServiceRequirement.scenario)
    ).all()
    forms = [
        FormOut(form_id=f.form_id, form_name=localized(f, "form_name", lang), form_url=f.form_url)
        for f in sorted(service.forms, key=lambda f: f.form_id)
    ]
    return ServiceDetail(**_summary(service, lang), scenarios=list(scenarios), forms=forms)


@router.get("/services/{service_id}/checklist", response_model=ChecklistResponse, responses=NOT_FOUND)
def service_checklist(
    service_id: int = Path(ge=1),
    scenario: str = Query("general", pattern=SCENARIO_PATTERN, max_length=50),
    lang: Lang = Query("en"),
    db: Session = Depends(db_connection),
):
    """The requirement list for a service in one scenario, e.g. first_time (FR03, FR04)."""
    service = _get_service_or_404(db, service_id)
    rows = db.scalars(
        select(ServiceRequirement)
        .options(joinedload(ServiceRequirement.requirement))
        .where(ServiceRequirement.service_id == service_id, ServiceRequirement.scenario == scenario)
        .order_by(ServiceRequirement.service_requirement_id)
    ).all()
    if not rows:
        raise not_found(
            "scenario_not_found",
            f"Service {service_id} has no requirements for the scenario '{scenario}'.",
        )
    items = [
        ChecklistItem(
            service_requirement_id=r.service_requirement_id,
            requirement_id=r.requirement_id,
            title=localized(r.requirement, "title", lang),
            description=localized(r.requirement, "description", lang),
            how_to_obtain=localized(r.requirement, "how_to_obtain", lang),
            official_source_url=r.requirement.official_source_url,
            last_verified_date=r.requirement.last_verified_date,
            is_mandatory=r.is_mandatory,
        )
        for r in rows
    ]
    return ChecklistResponse(
        service_id=service_id,
        service_name=localized(service, "service_name", lang),
        scenario=scenario,
        items=items,
        total=len(items),
    )
