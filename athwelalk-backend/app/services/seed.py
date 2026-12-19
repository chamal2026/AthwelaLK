"""Starting data, added only when it is missing: plans, feature switches, allowed websites, the admin user,
and (when SEED_SAMPLE_KNOWLEDGE=true) a few sample services so the chat has something to find.
Safe to run on every start.
"""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.app_settings import app_settings
from app.core.security import hash_password
from app.models.ext_models import FeatureFlag, FormGuide, Plan, SourceDomain, UserProfile
from app.models.pg_models import Department, Form, Requirement, Service, ServiceRequirement, User

PLANS = [
    # name, description, credits per month, messages per day, data MB, price label, default
    ("Free", "For everyday questions.", 100, 30, 50, "Free", True),
    ("Standard", "More messages and more downloads.", 500, 100, 250, "Standard", False),
    ("Pro", "For people who use the service a lot.", 2000, 300, 1000, "Pro", False),
]

FEATURES = [
    ("chat", "AI chat", "Chat with Athwela AI."),
    ("voice_input", "Voice input", "Speak the question instead of typing."),
    ("live_fetch", "Live government look-up", "Fetch current pages from official websites while answering."),
    ("doc_download", "Document downloads", "List and download stored government documents."),
    ("translation", "Sinhala and Tamil answers", "Translate answers into the user's language."),
    ("checklists", "Checklists", "Create and track checklists from a conversation."),
    ("qa", "Q&A page", "Public questions and answers."),
    ("registration", "New registrations", "Allow new people to register."),
    ("contact", "Contact form", "Let visitors send a message to the team."),
]

# The four official sources the project is limited to for now. Editable by an administrator.
# name, domain (covers www. and other sub-domains), start page used by "Sync"
SOURCES = [
    ("Department of Motor Traffic (DMT)", "dmt.gov.lk", "https://dmt.gov.lk/"),
    ("Inland Revenue Department (IRD)", "ird.gov.lk", "https://www.ird.gov.lk/SitePages/Default.aspx"),
    ("Government Information Centre (GIC)", "gic.gov.lk", "https://gic.gov.lk/"),
    ("Department of Immigration and Emigration", "immigration.gov.lk", "https://www.immigration.gov.lk/"),
]
# Earlier versions allowed these. They are removed on start-up so only the four above remain.
OLD_DEFAULT_DOMAINS = ("gov.lk", "drp.gov.lk", "rgd.gov.lk")


def _upgrade_tables(db: Session) -> None:
    """Add columns that older databases do not have yet (create_all never alters existing tables)."""
    for column, kind in (("start_url", "VARCHAR(500)"), ("last_synced_at", "TIMESTAMP"), ("last_sync_note", "VARCHAR(300)")):
        db.execute(text(f"ALTER TABLE source_domains ADD COLUMN IF NOT EXISTS {column} {kind}"))
    db.commit()


def seed_defaults(db: Session) -> None:
    for name, desc, credits, daily, mb, label, default in PLANS:
        if db.scalar(select(Plan).where(Plan.name == name)) is None:
            db.add(Plan(name=name, description=desc, monthly_credits=credits, daily_message_limit=daily,
                        data_limit_mb=mb, price_label=label, is_default=default))
    for key, label, desc in FEATURES:
        if db.get(FeatureFlag, key) is None:
            db.add(FeatureFlag(key=key, label=label, description=desc, is_enabled=True))
    _upgrade_tables(db)
    for old in db.scalars(select(SourceDomain).where(SourceDomain.domain.in_(OLD_DEFAULT_DOMAINS))).all():
        db.delete(old)
    for name, domain, start in SOURCES:
        row = db.scalar(select(SourceDomain).where(SourceDomain.domain == domain))
        if row is None:
            db.add(SourceDomain(name=name, domain=domain, start_url=start, is_enabled=True))
        elif not row.start_url:
            row.start_url = start
    db.flush()

    admin_email = app_settings.ADMIN_EMAIL.lower()
    if db.scalar(select(User).where(User.email == admin_email)) is None:
        admin = User(full_name="Administrator", email=admin_email, role="admin", language="en",
                     password_hash=hash_password(app_settings.ADMIN_PASSWORD))
        db.add(admin)
        db.flush()
        db.add(UserProfile(user_id=admin.user_id))
    db.commit()
    if app_settings.SEED_SAMPLE_KNOWLEDGE:
        seed_sample_knowledge(db)


# Sample entries. They are written in general terms (no fees, no exact addresses) and are NOT verified.
# An administrator must check each one against the official website and then set "last verified".
SAMPLE = [
    {
        "department": ("Department of Motor Traffic (DMT)", "dmt.gov.lk"),
        "service": ("Driving Licence",
                    "Apply for a new driving licence or renew one. SAMPLE ENTRY - verify on the official site."),
        "requirements": [
            ("National Identity Card", "Your valid NIC.", "Apply through the Department for Registration of Persons."),
            ("Medical certificate", "A medical report in the form the department asks for.",
             "A registered doctor can issue it. Check the DMT website for the exact format."),
            ("Completed application form", "The driving licence application form.",
             "Download it from the DMT website or collect it at the office."),
        ],
        "form": "Driving licence application form",
        "guide": ("How to fill the driving licence application form",
                  "Write in clear capital letters.\nCopy your full name exactly as on your NIC.\n"
                  "Choose the vehicle classes you are applying for.\nSign only in front of the officer if asked to.",
                  "Bring the original documents as well as copies."),
    },
    {
        "department": ("Inland Revenue Department (IRD)", "ird.gov.lk"),
        "service": ("Taxpayer Identification Number (TIN)",
                    "Register to get a TIN. SAMPLE ENTRY - verify on the official site."),
        "requirements": [
            ("National Identity Card", "Your valid NIC.", "Apply through the Department for Registration of Persons."),
            ("Proof of address", "A recent document showing your address.", "For example a utility bill in your name."),
        ],
        "form": None,
        "guide": None,
    },
    {
        "department": ("Department of Immigration and Emigration", "immigration.gov.lk"),
        "service": ("Passport",
                    "Apply for a new passport or renew an existing one. SAMPLE ENTRY - verify on the official site."),
        "requirements": [
            ("National Identity Card", "Your valid NIC.", "Apply through the Department for Registration of Persons."),
            ("Birth certificate", "A certified copy of your birth certificate.", "Ask your Divisional Secretariat."),
            ("Passport application form", "The application for a passport.",
             "Download it or collect it from the Immigration Department."),
        ],
        "form": "Passport application form",
        "guide": ("How to fill the passport application form",
                  "Use block letters and black ink.\nMatch your name and date of birth to your birth certificate.\n"
                  "Give a phone number that you can answer.\nDo not sign until you are at the counter.",
                  "Bring the original documents as well as copies."),
    },
]


def seed_sample_knowledge(db: Session) -> None:
    for item in SAMPLE:
        dep_name, domain = item["department"]
        dep = db.scalar(select(Department).where(Department.department_name == dep_name))
        if dep is None:
            dep = Department(department_name=dep_name, website=f"https://{domain}")
            db.add(dep)
            db.flush()
        name, desc = item["service"]
        svc = db.scalar(select(Service).where(Service.department_id == dep.department_id, Service.service_name == name))
        if svc is not None:
            continue
        svc = Service(department_id=dep.department_id, service_name=name, description=desc,
                      official_source_url=f"https://{domain}")
        db.add(svc)
        db.flush()
        for title, text, how in item["requirements"]:
            req = db.scalar(select(Requirement).where(Requirement.title == title))
            if req is None:
                req = Requirement(title=title, description=text, how_to_obtain=how)
                db.add(req)
                db.flush()
            db.add(ServiceRequirement(service_id=svc.service_id, requirement_id=req.requirement_id,
                                      scenario="general", is_mandatory=True))
        if item["form"]:
            form = Form(service_id=svc.service_id, form_name=item["form"], form_url=f"https://{domain}")
            db.add(form)
            db.flush()
            title, steps, tips = item["guide"]
            db.add(FormGuide(form_id=form.form_id, title=title, steps=steps, tips=tips))
    db.commit()
