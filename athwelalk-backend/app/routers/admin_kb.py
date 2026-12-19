"""Administrator API for the knowledge base: departments, services, requirements, forms, offices, documents."""
import re

from fastapi import APIRouter, Depends, File, Form as FormField, Path, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.app_settings import app_settings
from app.core.deps import DbSession, require_admin
from app.core.errors import ApiError, not_found
from app.core.pagination import PageParams
from app.models.ext_models import FormGuide, GovDocument
from app.models.pg_models import Department, Form, Office, OfficeService, Requirement, Service, ServiceRequirement
from app.schemas.admin import (
    DepartmentAdmin, DepartmentBody, DiscoveredLink, DiscoverRequest, DocumentAdmin, DocumentPatch, FetchRequest,
    FormAdmin, FormBody, GuideBody, OfficeAdmin, OfficeBody, RequirementAdmin, RequirementBody, ServiceAdmin,
    ServiceAdminDetail, ServiceBody,
)
from app.schemas.common import NOT_FOUND, ListResponse, Message
from app.services import gov_fetch, rag
from app.services.gov_fetch import FetchError

router = APIRouter(prefix="/admin", tags=["Admin - knowledge"], dependencies=[Depends(require_admin)])


def _save(db, message: str = "This item clashes with an existing one.") -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "conflict", message)
    rag.invalidate()


def _get(db, model, ident: int, code: str, label: str):
    row = db.get(model, ident)
    if row is None:
        raise not_found(code, f"{label} {ident} was not found.")
    return row


def _fields(body, model) -> dict:
    return {k: v for k, v in body.model_dump().items() if hasattr(model, k)}


# DEPARTMENTS

@router.get("/departments", response_model=ListResponse[DepartmentAdmin])
def list_departments(db: DbSession):
    rows = db.scalars(select(Department).order_by(Department.department_name)).all()
    return ListResponse(items=[DepartmentAdmin(department_id=d.department_id, **_dep(d)) for d in rows], total=len(rows))


def _dep(d) -> dict:
    return {k: getattr(d, k) for k in DepartmentBody.model_fields}


@router.post("/departments", response_model=DepartmentAdmin, status_code=201)
def create_department(body: DepartmentBody, db: DbSession):
    d = Department(**body.model_dump())
    db.add(d)
    _save(db, "A department with this name already exists.")
    return DepartmentAdmin(department_id=d.department_id, **_dep(d))


@router.put("/departments/{department_id}", response_model=DepartmentAdmin, responses=NOT_FOUND)
def update_department(body: DepartmentBody, db: DbSession, department_id: int = Path(ge=1)):
    d = _get(db, Department, department_id, "department_not_found", "Department")
    for k, v in body.model_dump().items():
        setattr(d, k, v)
    _save(db, "A department with this name already exists.")
    return DepartmentAdmin(department_id=d.department_id, **_dep(d))


@router.delete("/departments/{department_id}", response_model=Message, responses=NOT_FOUND)
def delete_department(db: DbSession, department_id: int = Path(ge=1)):
    d = _get(db, Department, department_id, "department_not_found", "Department")
    db.delete(d)
    _save(db, "This department still has services. Delete or move them first.")
    return Message(message="Department deleted.")


# SERVICES

def _service_out(s: Service) -> ServiceAdmin:
    return ServiceAdmin(service_id=s.service_id, department_name=s.department.department_name,
                        **{k: getattr(s, k) for k in ServiceBody.model_fields})


def _requirement_out(sr: ServiceRequirement) -> RequirementAdmin:
    r = sr.requirement
    return RequirementAdmin(
        service_requirement_id=sr.service_requirement_id, requirement_id=r.requirement_id, scenario=sr.scenario,
        is_mandatory=sr.is_mandatory, title=r.title, title_si=r.title_si, title_ta=r.title_ta,
        description=r.description, how_to_obtain=r.how_to_obtain, official_source_url=r.official_source_url,
        last_verified_date=r.last_verified_date)


def _form_out(db, f: Form) -> FormAdmin:
    has = db.scalar(select(func.count()).select_from(FormGuide).where(FormGuide.form_id == f.form_id)) or 0
    return FormAdmin(form_id=f.form_id, form_name=f.form_name, form_name_si=f.form_name_si,
                     form_name_ta=f.form_name_ta, form_url=f.form_url, has_guide=bool(has))


def _service_detail(db, s: Service) -> ServiceAdminDetail:
    return ServiceAdminDetail(**_service_out(s).model_dump(),
                              requirements=[_requirement_out(sr) for sr in s.service_requirements],
                              forms=[_form_out(db, f) for f in s.forms])


@router.get("/services", response_model=ListResponse[ServiceAdmin])
def list_services(db: DbSession, page: PageParams = Depends(), q: str | None = Query(None, max_length=100)):
    stmt = select(Service)
    if q:
        stmt = stmt.where(Service.service_name.icontains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Service.service_name).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[_service_out(s) for s in rows], total=total)


@router.get("/services/{service_id}", response_model=ServiceAdminDetail, responses=NOT_FOUND)
def get_service(db: DbSession, service_id: int = Path(ge=1)):
    return _service_detail(db, _get(db, Service, service_id, "service_not_found", "Service"))


@router.post("/services", response_model=ServiceAdminDetail, status_code=201)
def create_service(body: ServiceBody, db: DbSession):
    _get(db, Department, body.department_id, "department_not_found", "Department")
    s = Service(**body.model_dump())
    db.add(s)
    _save(db, "This department already has a service with this name.")
    return _service_detail(db, s)


@router.put("/services/{service_id}", response_model=ServiceAdminDetail, responses=NOT_FOUND)
def update_service(body: ServiceBody, db: DbSession, service_id: int = Path(ge=1)):
    s = _get(db, Service, service_id, "service_not_found", "Service")
    _get(db, Department, body.department_id, "department_not_found", "Department")
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    _save(db, "This department already has a service with this name.")
    return _service_detail(db, s)


@router.delete("/services/{service_id}", response_model=Message, responses=NOT_FOUND)
def delete_service(db: DbSession, service_id: int = Path(ge=1)):
    s = _get(db, Service, service_id, "service_not_found", "Service")
    db.delete(s)
    _save(db, "This service is used by saved applications and cannot be deleted.")
    return Message(message="Service deleted.")


# REQUIREMENTS (documents a citizen must bring)

@router.post("/services/{service_id}/requirements", response_model=RequirementAdmin, status_code=201)
def add_requirement(body: RequirementBody, db: DbSession, service_id: int = Path(ge=1)):
    _get(db, Service, service_id, "service_not_found", "Service")
    req = db.scalar(select(Requirement).where(func.lower(Requirement.title) == body.title.lower()))
    if req is None:
        req = Requirement(**_fields(body, Requirement))
        db.add(req)
        db.flush()
    else:
        for k, v in _fields(body, Requirement).items():
            if v is not None:
                setattr(req, k, v)
    sr = ServiceRequirement(service_id=service_id, requirement_id=req.requirement_id,
                            scenario=body.scenario, is_mandatory=body.is_mandatory)
    db.add(sr)
    _save(db, "This service already has that requirement for this scenario.")
    return _requirement_out(sr)


@router.put("/service-requirements/{service_requirement_id}", response_model=RequirementAdmin, responses=NOT_FOUND)
def update_requirement(body: RequirementBody, db: DbSession, service_requirement_id: int = Path(ge=1)):
    sr = _get(db, ServiceRequirement, service_requirement_id, "requirement_not_found", "Requirement")
    for k, v in _fields(body, Requirement).items():
        setattr(sr.requirement, k, v)
    sr.scenario, sr.is_mandatory = body.scenario, body.is_mandatory
    _save(db, "This service already has that requirement for this scenario.")
    return _requirement_out(sr)


@router.delete("/service-requirements/{service_requirement_id}", response_model=Message, responses=NOT_FOUND)
def remove_requirement(db: DbSession, service_requirement_id: int = Path(ge=1)):
    sr = _get(db, ServiceRequirement, service_requirement_id, "requirement_not_found", "Requirement")
    req_id = sr.requirement_id
    db.delete(sr)
    db.flush()
    still_used = db.scalar(select(func.count()).select_from(ServiceRequirement).where(ServiceRequirement.requirement_id == req_id))
    if not still_used:                      # nothing else uses it: tidy up
        try:
            db.delete(db.get(Requirement, req_id))
            db.flush()
        except IntegrityError:
            db.rollback()
            return Message(message="Requirement removed.")
    _save(db)
    return Message(message="Requirement removed.")


# FORMS AND "HOW TO FILL" GUIDES

@router.post("/services/{service_id}/forms", response_model=FormAdmin, status_code=201)
def add_form(body: FormBody, db: DbSession, service_id: int = Path(ge=1)):
    _get(db, Service, service_id, "service_not_found", "Service")
    f = Form(service_id=service_id, **body.model_dump())
    db.add(f)
    _save(db)
    return _form_out(db, f)


@router.put("/forms/{form_id}", response_model=FormAdmin, responses=NOT_FOUND)
def update_form(body: FormBody, db: DbSession, form_id: int = Path(ge=1)):
    f = _get(db, Form, form_id, "form_not_found", "Form")
    for k, v in body.model_dump().items():
        setattr(f, k, v)
    _save(db)
    return _form_out(db, f)


@router.delete("/forms/{form_id}", response_model=Message, responses=NOT_FOUND)
def delete_form(db: DbSession, form_id: int = Path(ge=1)):
    db.delete(_get(db, Form, form_id, "form_not_found", "Form"))
    _save(db)
    return Message(message="Form deleted.")


@router.put("/forms/{form_id}/guide", response_model=GuideBody, responses=NOT_FOUND)
def set_form_guide(body: GuideBody, db: DbSession, form_id: int = Path(ge=1)):
    _get(db, Form, form_id, "form_not_found", "Form")
    g = db.scalar(select(FormGuide).where(FormGuide.form_id == form_id))
    if g is None:
        g = FormGuide(form_id=form_id, **body.model_dump())
        db.add(g)
    else:
        for k, v in body.model_dump().items():
            setattr(g, k, v)
    db.commit()
    return body


@router.get("/forms/{form_id}/guide", response_model=GuideBody, responses=NOT_FOUND)
def get_form_guide(db: DbSession, form_id: int = Path(ge=1)):
    g = db.scalar(select(FormGuide).where(FormGuide.form_id == form_id))
    if g is None:
        raise not_found("guide_not_found", "This form has no guide yet.")
    return GuideBody(title=g.title, steps=g.steps, tips=g.tips)


@router.put("/documents/{document_id}/guide", response_model=GuideBody, responses=NOT_FOUND)
def set_document_guide(body: GuideBody, db: DbSession, document_id: int = Path(ge=1)):
    _get(db, GovDocument, document_id, "document_not_found", "Document")
    g = db.scalar(select(FormGuide).where(FormGuide.document_id == document_id))
    if g is None:
        g = FormGuide(document_id=document_id, **body.model_dump())
        db.add(g)
    else:
        for k, v in body.model_dump().items():
            setattr(g, k, v)
    db.commit()
    return body


# OFFICES (head offices and regional / village offices)

def _office_out(db, o: Office) -> OfficeAdmin:
    ids = db.scalars(select(OfficeService.service_id).where(OfficeService.office_id == o.office_id)).all()
    return OfficeAdmin(
        office_id=o.office_id, department_id=o.department_id, office_name=o.office_name, office_name_si=o.office_name_si,
        office_name_ta=o.office_name_ta, address=o.address, district=o.district,
        latitude=float(o.latitude) if o.latitude is not None else None,
        longitude=float(o.longitude) if o.longitude is not None else None,
        opening_hours=o.opening_hours, phone=o.phone, service_ids=list(ids))


def _set_services(db, office: Office, service_ids: list[int]) -> None:
    ids = set(service_ids)
    found = set(db.scalars(select(Service.service_id).where(Service.service_id.in_(ids))).all()) if ids else set()
    if found != ids:
        raise not_found("service_not_found", f"Service {sorted(ids - found)[0]} was not found.")
    db.query(OfficeService).filter(OfficeService.office_id == office.office_id).delete()
    for sid in ids:
        db.add(OfficeService(office_id=office.office_id, service_id=sid))


@router.get("/offices", response_model=ListResponse[OfficeAdmin])
def list_offices(db: DbSession, page: PageParams = Depends()):
    total = db.scalar(select(func.count()).select_from(Office)) or 0
    rows = db.scalars(select(Office).order_by(Office.office_name).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[_office_out(db, o) for o in rows], total=total)


@router.post("/offices", response_model=OfficeAdmin, status_code=201)
def create_office(body: OfficeBody, db: DbSession):
    _get(db, Department, body.department_id, "department_not_found", "Department")
    o = Office(**{k: v for k, v in body.model_dump().items() if k != "service_ids"})
    db.add(o)
    db.flush()
    _set_services(db, o, body.service_ids)
    _save(db)
    return _office_out(db, o)


@router.put("/offices/{office_id}", response_model=OfficeAdmin, responses=NOT_FOUND)
def update_office(body: OfficeBody, db: DbSession, office_id: int = Path(ge=1)):
    o = _get(db, Office, office_id, "office_not_found", "Office")
    _get(db, Department, body.department_id, "department_not_found", "Department")
    for k, v in body.model_dump().items():
        if k != "service_ids":
            setattr(o, k, v)
    _set_services(db, o, body.service_ids)
    _save(db)
    return _office_out(db, o)


@router.delete("/offices/{office_id}", response_model=Message, responses=NOT_FOUND)
def delete_office(db: DbSession, office_id: int = Path(ge=1)):
    db.delete(_get(db, Office, office_id, "office_not_found", "Office"))
    _save(db)
    return Message(message="Office deleted.")


# DOCUMENTS (local store)

def _doc_out(d: GovDocument) -> DocumentAdmin:
    return DocumentAdmin(
        document_id=d.document_id, title=d.title, description=d.description, category=d.category,
        source_name=d.source_name, source_url=d.source_url, file_name=d.file_name, has_file=bool(d.file_path),
        mime_type=d.mime_type, size_bytes=d.size_bytes, service_id=d.service_id, is_published=d.is_published,
        last_verified_date=d.last_verified_date, fetched_at=d.fetched_at, refresh_hours=d.refresh_hours,
        text_length=len(d.content_text or ""), created_at=d.created_at)


@router.get("/documents", response_model=ListResponse[DocumentAdmin])
def list_documents(db: DbSession, page: PageParams = Depends(), q: str | None = Query(None, max_length=100)):
    stmt = select(GovDocument)
    if q:
        stmt = stmt.where(GovDocument.title.icontains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(GovDocument.created_at.desc()).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[_doc_out(d) for d in rows], total=total)


@router.post("/documents/upload", response_model=DocumentAdmin, status_code=201)
async def upload_document(
    db: DbSession, file: UploadFile = File(...), title: str = FormField(..., min_length=1, max_length=200),
    description: str | None = FormField(None), category: str | None = FormField(None, max_length=60),
    service_id: int | None = FormField(None, ge=1), source_name: str | None = FormField(None, max_length=150),
):
    """Add a document by hand: forms, regional office leaflets, village-level notices."""
    data = await file.read(app_settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > app_settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ApiError(413, "payload_too_large", f"The file is larger than {app_settings.MAX_UPLOAD_MB} MB.")
    if not data:
        raise ApiError(400, "empty_file", "The file is empty.")
    if service_id is not None:
        _get(db, Service, service_id, "service_not_found", "Service")
    doc = gov_fetch.store_document(
        db, data=data, mime=file.content_type or "application/octet-stream", file_name=file.filename or "document",
        title=title, source_url=None, source_name=source_name or "Uploaded by an administrator",
        description=description, category=category, service_id=service_id)
    db.commit()
    return _doc_out(doc)


def _fetch_error(e: FetchError) -> ApiError:
    return ApiError(400, "fetch_failed", str(e))


@router.post("/documents/import-url", response_model=DocumentAdmin, status_code=201)
def import_document(body: FetchRequest, db: DbSession):
    """Download a document from an allowed official website and keep a copy."""
    if body.service_id is not None:
        _get(db, Service, body.service_id, "service_not_found", "Service")
    try:
        doc = gov_fetch.import_url(db, body.url, title=body.title, description=body.description,
                                   category=body.category, service_id=body.service_id,
                                   refresh_hours=body.refresh_hours)
    except FetchError as e:
        raise _fetch_error(e)
    db.commit()
    return _doc_out(doc)


@router.post("/documents/discover", response_model=ListResponse[DiscoveredLink])
def discover(body: DiscoverRequest, db: DbSession):
    """List the downloadable files linked from a page on an allowed website."""
    try:
        data, mime, final = gov_fetch.fetch(db, body.url)
    except FetchError as e:
        raise _fetch_error(e)
    links = gov_fetch.discover_links(data, final)
    return ListResponse(items=[DiscoveredLink(title=l["title"], url=l["url"], file_name=l["file_name"]) for l in links],
                        total=len(links))


@router.patch("/documents/{document_id}", response_model=DocumentAdmin, responses=NOT_FOUND)
def update_document(body: DocumentPatch, db: DbSession, document_id: int = Path(ge=1)):
    d = _get(db, GovDocument, document_id, "document_not_found", "Document")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("service_id") is not None:
        _get(db, Service, changes["service_id"], "service_not_found", "Service")
    for k, v in changes.items():
        setattr(d, k, v)
    _save(db)
    return _doc_out(d)


@router.post("/documents/{document_id}/refresh", response_model=Message, responses=NOT_FOUND)
def refresh(db: DbSession, document_id: int = Path(ge=1)):
    d = _get(db, GovDocument, document_id, "document_not_found", "Document")
    try:
        changed = gov_fetch.refresh_document(db, d)
    except FetchError as e:
        raise _fetch_error(e)
    db.commit()
    return Message(message="Updated with the latest version." if changed else "Already up to date.")


@router.delete("/documents/{document_id}", response_model=Message, responses=NOT_FOUND)
def delete_document(db: DbSession, document_id: int = Path(ge=1)):
    d = _get(db, GovDocument, document_id, "document_not_found", "Document")
    path = gov_fetch.file_path(d)
    db.delete(d)
    _save(db)
    if path:
        path.unlink(missing_ok=True)
    return Message(message="Document deleted.")
