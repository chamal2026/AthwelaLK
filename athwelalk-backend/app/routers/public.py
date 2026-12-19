"""Public numbers for the landing page and the feature switches the app reads."""
from fastapi import APIRouter
from sqlalchemy import func, select

from app.models.ext_models import Checklist, Conversation, FeatureFlag, GovDocument, Plan
from app.models.pg_models import Service, User
from app.schemas.common import ListResponse
from app.schemas.admin import PlanBody
from app.schemas.qa import FeatureOut, PublicStats
from app.core.deps import DbSession

router = APIRouter(tags=["Public"])


@router.get("/stats/public", response_model=PublicStats)
def public_stats(db: DbSession):
    """The 'members using our service' numbers on the landing page."""
    count = lambda col: db.scalar(select(func.count()).select_from(col)) or 0  # noqa: E731
    return PublicStats(
        members=count(User), conversations=count(Conversation), checklists=count(Checklist),
        documents=db.scalar(select(func.count()).select_from(GovDocument).where(GovDocument.is_published.is_(True))) or 0,
        services=count(Service))


@router.get("/features", response_model=ListResponse[FeatureOut])
def features(db: DbSession):
    """Which features are switched on. The app hides or locks the ones that are off."""
    rows = db.scalars(select(FeatureFlag).order_by(FeatureFlag.key)).all()
    return ListResponse(items=[FeatureOut(key=f.key, label=f.label, is_enabled=f.is_enabled) for f in rows], total=len(rows))


@router.get("/plans", response_model=ListResponse[PlanBody])
def public_plans(db: DbSession):
    """The packages an administrator has set up. Shown in the 'Free' plan window of the chat page (no payments)."""
    rows = db.scalars(select(Plan).order_by(Plan.plan_id)).all()
    return ListResponse(items=rows, total=len(rows))
