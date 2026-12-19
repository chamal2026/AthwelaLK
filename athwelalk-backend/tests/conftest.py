"""Test setup.

The tests use the same PostgreSQL database as the app (your .env), because the schema uses
PostgreSQL-only features. Every tests runs inside one transaction that is rolled back at the
end, so the tests never leave rows behind in your dev database.

Run from the backend folder:   python -m pytest -q
"""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import db_connection, engine, init_model
from app.main import app
from app.models.pg_models import (
    Department, Form, Office, Requirement, Service, ServiceRequirement,
)


@pytest.fixture(scope="session", autouse=True)
def _tables():
    init_model()          # make sure the tables exist
    yield


@pytest.fixture()
def db():
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", autoflush=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db):
    app.dependency_overrides[db_connection] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def sample(db):
    """A small set of tests rows. Names start with "ZZ Test" so they are easy to spot."""
    dept = Department(
        department_name="ZZ Test Department",
        department_name_si="ZZ පරීක්ෂණ දෙපාර්තමේන්තුව",
        website="https://example.gov.lk",
    )
    db.add(dept)
    db.flush()

    service = Service(
        department_id=dept.department_id,
        service_name="ZZ Test Passport",
        service_name_si="ZZ පරීක්ෂණ ගමන් බලපත්‍රය",
        description="Test description",
        processing_days=14,
        last_verified_date=date(2026, 11, 1),
    )
    other = Service(department_id=dept.department_id, service_name="ZZ Test Licence")
    db.add_all([service, other])
    db.flush()

    birth = Requirement(title="ZZ Birth certificate", title_si="ZZ උප්පැන්න සහතිකය",
                        description="Original copy", how_to_obtain="Divisional Secretariat")
    photo = Requirement(title="ZZ Photograph")
    db.add_all([birth, photo])
    db.flush()

    db.add_all([
        ServiceRequirement(service_id=service.service_id, requirement_id=birth.requirement_id,
                           scenario="first_time", is_mandatory=True),
        ServiceRequirement(service_id=service.service_id, requirement_id=photo.requirement_id,
                           scenario="first_time", is_mandatory=False),
        ServiceRequirement(service_id=service.service_id, requirement_id=birth.requirement_id,
                           scenario="renewal", is_mandatory=True),
        Form(service_id=service.service_id, form_name="ZZ Application form", form_url="https://example.gov.lk/form.pdf"),
    ])

    office = Office(department_id=dept.department_id, office_name="ZZ Test Office", district="ZZDistrict",
                    latitude=6.9271, longitude=79.8612)
    no_map = Office(department_id=dept.department_id, office_name="ZZ Office without map", district="ZZDistrict")
    office.services.append(service)
    db.add_all([office, no_map])
    db.flush()

    return {"department": dept, "service": service, "other": other, "office": office, "no_map": no_map}


# ---- helpers for the feature tests -------------------------------------------------------

from app.models.ext_models import FeatureFlag, Plan, SourceDomain  # noqa: E402
from app.services import llm, rag, translate  # noqa: E402
from app.services.seed import seed_defaults  # noqa: E402


@pytest.fixture()
def seeded(db):
    """Plans, feature switches, allowed websites and the admin user (inside the test transaction)."""
    seed_defaults(db)
    rag.invalidate()
    yield
    rag.invalidate()


@pytest.fixture()
def no_llm(monkeypatch):
    """Pretend Ollama is switched off: the chat uses its built-in writer."""
    def down(*a, **k):
        raise llm.LLMUnavailable("off")
    monkeypatch.setattr(llm, "chat", down)
    monkeypatch.setattr(llm, "is_available", lambda force=False: False)
    monkeypatch.setattr(translate, "translate", lambda text, source, target: None)


def register(client, email="citizen@example.lk", name="Test Citizen"):
    r = client.post("/api/v1/auth/register", json={"full_name": name, "email": email, "password": "password123"})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def admin_headers(client):
    r = client.post("/api/v1/auth/login", json={"email": "admin@athwelalk.lk", "password": "ChangeMe123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture()
def quokka(db):
    """A service with a word nobody else uses, so searches in the tests always find exactly this one."""
    from app.models.ext_models import FormGuide
    dept = Department(department_name="ZZ Quokka Department")
    db.add(dept)
    db.flush()
    svc = Service(department_id=dept.department_id, service_name="ZZ Quokka Permit",
                  description="Permit for quokka owners", official_source_url="https://gov.lk")
    db.add(svc)
    db.flush()
    r1 = Requirement(title="ZZ Quokka certificate", description="Proof of quokka", how_to_obtain="Quokka office")
    r2 = Requirement(title="ZZ Quokka photo")
    db.add_all([r1, r2])
    db.flush()
    db.add_all([ServiceRequirement(service_id=svc.service_id, requirement_id=r1.requirement_id, scenario="general"),
                ServiceRequirement(service_id=svc.service_id, requirement_id=r2.requirement_id, scenario="general")])
    form = Form(service_id=svc.service_id, form_name="ZZ Quokka form", form_url="https://gov.lk/quokka.pdf")
    db.add(form)
    db.flush()
    db.add(FormGuide(form_id=form.form_id, title="Fill the quokka form", steps="Write your name\nSign at the counter"))
    db.flush()
    rag.invalidate()
    return svc
