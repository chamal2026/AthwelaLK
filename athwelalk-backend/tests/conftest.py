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
