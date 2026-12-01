"""
These mirror database/database_schema.sql (the official schema). If you change
one, change the other, then run:  python -m scripts.verify_models

Languages: English is the base column (e.g. service_name). Sinhala and Tamil
live in the *_si / *_ta columns next to it. They are nullable, so a row can be
added in English first and translated later; the API falls back to English.
"""
from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import relationship

from app.db.postgresDB import Base

# scenario = lower-case snake_case label, e.g. general, first_time, renewal, lost_or_damaged
SCENARIO_PATTERN = "^[a-z][a-z0-9_]*$"
DOC_CHECK_STATUSES = ("pending", "passed", "failed", "needs_review")



# USERS
class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('citizen', 'admin')", name="users_role_check"),
        CheckConstraint("language IN ('en', 'si', 'ta')", name="users_language_check"),
    )

    user_id = Column(Integer, primary_key=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(250), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, server_default="citizen")
    language = Column(String(10), nullable=False, server_default="en")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")



# GOVERNMENT INFORMATION (knowledge base) - English + Sinhala + Tamil

class Department(Base):
    __tablename__ = "departments"

    department_id = Column(Integer, primary_key=True)
    department_name = Column(String(150), nullable=False, unique=True)
    department_name_si = Column(String(250))
    department_name_ta = Column(String(250))
    website = Column(String(255))
    phone = Column(String(30))
    email = Column(String(150))

    services = relationship("Service", back_populates="department")
    offices = relationship("Office", back_populates="department", cascade="all, delete-orphan")


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("department_id", "service_name", name="services_department_id_service_name_key"),
        CheckConstraint("processing_days IS NULL OR processing_days >= 0", name="services_processing_days_check"),
    )

    service_id = Column(Integer, primary_key=True)
    department_id = Column(Integer, ForeignKey("departments.department_id", ondelete="RESTRICT"), nullable=False)
    service_name = Column(String(150), nullable=False)
    service_name_si = Column(String(250))
    service_name_ta = Column(String(250))
    description = Column(Text)
    description_si = Column(Text)
    description_ta = Column(Text)
    processing_days = Column(Integer)
    official_source_url = Column(String(255))
    last_verified_date = Column(Date)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    department = relationship("Department", back_populates="services")
    service_requirements = relationship("ServiceRequirement", back_populates="service", cascade="all, delete-orphan")
    forms = relationship("Form", back_populates="service", cascade="all, delete-orphan")
    offices = relationship("Office", secondary="office_services", back_populates="services")


class Requirement(Base):
    __tablename__ = "requirements"

    requirement_id = Column(Integer, primary_key=True)
    title = Column(String(150), nullable=False)
    title_si = Column(String(250))
    title_ta = Column(String(250))
    description = Column(Text)
    description_si = Column(Text)
    description_ta = Column(Text)
    how_to_obtain = Column(Text)
    how_to_obtain_si = Column(Text)
    how_to_obtain_ta = Column(Text)
    official_source_url = Column(String(255))
    last_verified_date = Column(Date)

    service_requirements = relationship("ServiceRequirement", back_populates="requirement")


class ServiceRequirement(Base):
    __tablename__ = "service_requirements"
    __table_args__ = (
        UniqueConstraint("service_id", "requirement_id", "scenario",
                         name="service_requirements_service_id_requirement_id_scenario_key"),
        CheckConstraint(f"scenario ~ '{SCENARIO_PATTERN}'", name="service_requirements_scenario_check"),
    )

    service_requirement_id = Column(Integer, primary_key=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="CASCADE"), nullable=False)
    requirement_id = Column(Integer, ForeignKey("requirements.requirement_id", ondelete="RESTRICT"), nullable=False)
    scenario = Column(String(50), nullable=False, server_default="general")
    is_mandatory = Column(Boolean, nullable=False, server_default="true")

    service = relationship("Service", back_populates="service_requirements")
    requirement = relationship("Requirement", back_populates="service_requirements")


class Office(Base):
    __tablename__ = "offices"
    __table_args__ = (
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="offices_latitude_check"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="offices_longitude_check"),
    )

    office_id = Column(Integer, primary_key=True)
    department_id = Column(Integer, ForeignKey("departments.department_id", ondelete="CASCADE"), nullable=False)
    office_name = Column(String(150), nullable=False)
    office_name_si = Column(String(250))
    office_name_ta = Column(String(250))
    address = Column(String(255))
    address_si = Column(String(400))
    address_ta = Column(String(400))
    district = Column(String(50))
    latitude = Column(Numeric(9, 6))
    longitude = Column(Numeric(9, 6))
    opening_hours = Column(String(100))
    phone = Column(String(30))

    department = relationship("Department", back_populates="offices")
    services = relationship("Service", secondary="office_services", back_populates="offices")


class OfficeService(Base):
    __tablename__ = "office_services"

    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="CASCADE"), primary_key=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="CASCADE"), primary_key=True)


class Form(Base):
    __tablename__ = "forms"

    form_id = Column(Integer, primary_key=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="CASCADE"), nullable=False)
    form_name = Column(String(150), nullable=False)
    form_name_si = Column(String(250))
    form_name_ta = Column(String(250))
    form_url = Column(String(255), nullable=False)

    service = relationship("Service", back_populates="forms")


# CITIZEN APPLICATIONS (checklists and progress)

class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(f"scenario ~ '{SCENARIO_PATTERN}'", name="applications_scenario_check"),
    )

    application_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="RESTRICT"), nullable=False)
    scenario = Column(String(50), nullable=False, server_default="general")
    target_date = Column(Date)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    user = relationship("User", back_populates="applications")
    service = relationship("Service")
    checklist = relationship("ApplicationRequirement", back_populates="application", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="application")


class ApplicationRequirement(Base):
    __tablename__ = "application_requirements"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'not_applicable')",
                        name="application_requirements_status_check"),
        UniqueConstraint("application_id", "service_requirement_id",
                         name="uq_app_req_application_service_req"),
    )

    app_req_id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False)
    service_requirement_id = Column(
        Integer, ForeignKey("service_requirements.service_requirement_id", ondelete="RESTRICT"), nullable=False)
    status = Column(String(20), nullable=False, server_default="pending")

    application = relationship("Application", back_populates="checklist")
    service_requirement = relationship("ServiceRequirement")
    check_results = relationship("DocumentCheckResult", back_populates="application_requirement",
                                 cascade="all, delete-orphan")


class DocumentCheckResult(Base):
    """Outcome of an AI-assisted check. Status only: no files, no NIC/document numbers."""
    __tablename__ = "document_check_results"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'passed', 'failed', 'needs_review')",
                        name="document_check_results_status_check"),
    )

    check_id = Column(Integer, primary_key=True)
    app_req_id = Column(Integer, ForeignKey("application_requirements.app_req_id", ondelete="CASCADE"),
                        nullable=False)
    status = Column(String(30), nullable=False)
    generic_notes_no_personal_data = Column(Text)
    checked_at = Column(DateTime, nullable=False, server_default=func.now())

    application_requirement = relationship("ApplicationRequirement", back_populates="check_results")


# NOTIFICATIONS, AI LOG, KNOWLEDGE-BASE SOURCES

class Notification(Base):
    __tablename__ = "notifications"

    notification_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    application_id = Column(Integer, ForeignKey("applications.application_id", ondelete="CASCADE"))
    message = Column(String(255), nullable=False)
    remind_date = Column(Date)
    is_read = Column(Boolean, nullable=False, server_default="false")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    user = relationship("User", back_populates="notifications")
    application = relationship("Application", back_populates="notifications")


class AIQuery(Base):
    """Redacted AI question/answer log. Never store personal data here."""
    __tablename__ = "ai_queries"

    query_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"))
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"))
    question_redacted = Column(Text, nullable=False)
    answer_redacted = Column(Text)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class KnowledgeBaseReference(Base):
    __tablename__ = "knowledge_base_references"

    ref_id = Column(Integer, primary_key=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="CASCADE"), nullable=False)
    requirement_id = Column(Integer, ForeignKey("requirements.requirement_id", ondelete="CASCADE"))
    source_title = Column(String(255), nullable=False)
    source_url = Column(String(255), nullable=False)
    last_verified = Column(Date)
    notes = Column(Text)


# INDEXES (same names as database/database_schema.sql)

Index("idx_users_full_name", User.full_name)          # admin search by name (FR31)
Index("idx_services_department", Service.department_id)
Index("idx_service_req_service", ServiceRequirement.service_id)
Index("idx_service_req_requirement", ServiceRequirement.requirement_id)
Index("idx_offices_department", Office.department_id)
Index("idx_offices_district", Office.district)
Index("idx_office_services_service", OfficeService.service_id)
Index("idx_forms_service", Form.service_id)
Index("idx_applications_user", Application.user_id)
Index("idx_applications_service", Application.service_id)
Index("idx_app_req_application", ApplicationRequirement.application_id)
Index("idx_app_req_service_req", ApplicationRequirement.service_requirement_id)
Index("idx_doc_check_app_req", DocumentCheckResult.app_req_id)
Index("idx_notifications_user_unread", Notification.user_id, Notification.is_read)
Index("idx_notifications_remind_date", Notification.remind_date)
Index("idx_ai_queries_user", AIQuery.user_id)
Index("idx_kb_refs_service", KnowledgeBaseReference.service_id)


# VIEW: application progress (create_all only makes tables, so init_model runs this)

PROGRESS_VIEW_SQL = """
CREATE OR REPLACE VIEW v_application_progress AS
SELECT
    a.application_id, a.user_id, a.service_id,
    COUNT(*) FILTER (WHERE ar.status <> 'not_applicable') AS total_items,
    COUNT(*) FILTER (WHERE ar.status = 'completed')       AS completed_items,
    CASE
        WHEN COUNT(*) FILTER (WHERE ar.status <> 'not_applicable') = 0 THEN 0
        ELSE ROUND(100.0 * COUNT(*) FILTER (WHERE ar.status = 'completed')
                   / COUNT(*) FILTER (WHERE ar.status <> 'not_applicable'), 0)
    END AS completion_percent
FROM applications a
LEFT JOIN application_requirements ar ON ar.application_id = a.application_id
GROUP BY a.application_id, a.user_id, a.service_id
"""

__all__ = [
    "Base", "User", "Department", "Service", "Requirement", "ServiceRequirement", "Office",
    "OfficeService", "Form", "Application", "ApplicationRequirement", "DocumentCheckResult",
    "Notification", "AIQuery", "KnowledgeBaseReference", "PROGRESS_VIEW_SQL",
]
