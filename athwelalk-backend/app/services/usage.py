"""Plans, credits and data use per user.

Every chat message costs credits and counts the bytes sent and received. A user's limits
come from their plan, unless an administrator set an override in user_profiles.
Administrators are not limited, but their use is still recorded.
"""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.timeutil import utcnow
from app.models.ext_models import Plan, UsageEvent, UserProfile
from app.models.pg_models import User

CREDIT_COST = {"chat": 1, "live_fetch": 2, "translation": 1, "download": 0}
MB = 1024 * 1024


def period_start() -> datetime:
    now = utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def default_plan(db: Session) -> Plan | None:
    return db.scalar(select(Plan).where(Plan.is_default.is_(True)).order_by(Plan.plan_id))


def get_profile(db: Session, user: User) -> UserProfile:
    """The user's profile row; created on first use with the default plan."""
    profile = db.get(UserProfile, user.user_id)
    if profile is None:
        plan = default_plan(db)
        profile = UserProfile(user_id=user.user_id, plan_id=plan.plan_id if plan else None)
        db.add(profile)
        db.flush()
    return profile


def limits_for(profile: UserProfile) -> dict:
    plan = profile.plan
    return {
        "credits": profile.credits_override if profile.credits_override is not None
        else (plan.monthly_credits if plan else 100),
        "daily": profile.daily_limit_override if profile.daily_limit_override is not None
        else (plan.daily_message_limit if plan else 30),
        "data_mb": profile.data_limit_mb_override if profile.data_limit_mb_override is not None
        else (plan.data_limit_mb if plan else 50),
    }


def usage_summary(db: Session, user: User) -> dict:
    profile = get_profile(db, user)
    limits = limits_for(profile)
    start = period_start()
    credits_used, data_used = db.execute(
        select(func.coalesce(func.sum(UsageEvent.credits), 0), func.coalesce(func.sum(UsageEvent.data_bytes), 0))
        .where(UsageEvent.user_id == user.user_id, UsageEvent.created_at >= start)
    ).one()
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    messages_today = db.scalar(
        select(func.count()).select_from(UsageEvent)
        .where(UsageEvent.user_id == user.user_id, UsageEvent.kind == "chat", UsageEvent.created_at >= today)
    )
    unlimited = user.role == "admin"
    return {
        "plan": profile.plan.name if profile.plan else "None",
        "price_label": profile.plan.price_label if profile.plan else "",
        "unlimited": unlimited,
        "credits_used": int(credits_used),
        "credits_limit": limits["credits"],
        "credits_left": None if unlimited else max(0, limits["credits"] - int(credits_used)),
        "data_used_bytes": int(data_used),
        "data_limit_bytes": limits["data_mb"] * MB,
        "messages_today": int(messages_today),
        "daily_limit": limits["daily"],
        "period_start": start,
    }


def check_can_chat(db: Session, user: User) -> None:
    """Raise a clear error when the user has used up a limit."""
    s = usage_summary(db, user)
    if s["unlimited"]:
        return
    if s["messages_today"] >= s["daily_limit"]:
        raise ApiError(429, "daily_limit_reached",
                       f"You have reached today's limit of {s['daily_limit']} messages. Please try again tomorrow.")
    if s["credits_used"] >= s["credits_limit"]:
        raise ApiError(402, "credits_exhausted", "You have used all your credits for this month.")
    if s["data_used_bytes"] >= s["data_limit_bytes"]:
        raise ApiError(402, "data_limit_reached", "You have reached your data limit for this month.")


def record(db: Session, user: User, kind: str, credits: int, data_bytes: int, detail: str = "") -> None:
    now = utcnow()
    db.add(UsageEvent(user_id=user.user_id, kind=kind, credits=credits, data_bytes=data_bytes,
                      detail=detail[:255], created_at=now))
    get_profile(db, user).last_active_at = now
