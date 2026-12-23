"""Administrator API: dashboard, users and their usage, plans, feature locks, sources, Q&A, messages."""
from datetime import timedelta

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, select

from app.core.app_settings import app_settings
from app.core.deps import AdminUser, DbSession, require_admin
from app.core.errors import ApiError, not_found
from app.core.pagination import PageParams
from app.core.timeutil import utcnow
from app.models.ext_models import (
    ChatMessage, Checklist, ContactMessage, Conversation, FeatureFlag, GovDocument, Plan, QAQuestion,
    SourceDomain, UsageEvent, UserProfile,
)
from app.models.pg_models import Service, User
from app.schemas.admin import (
    AdminConversationRow, ContactRow, DashboardOut, FeatureAdmin, FeaturePatch, PlanBody, PlanOut, QAAdminRow,
    QAAnswer, SourceBody, SourceOut, SyncResult, UserDetail, UserPatch, UserRow,
)
from app.schemas.common import NOT_FOUND, ListResponse, Message
from app.schemas.chat import ConversationDetail
from urllib.parse import urlparse

from app.services import gov_fetch, llm, usage
from app.services.translate import provider as translation_provider

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


def _count(db, stmt) -> int:
    return db.scalar(select(func.count()).select_from(stmt.subquery())) or 0


# DASHBOARD

@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: DbSession):
    start = usage.period_start()
    week = utcnow().replace(microsecond=0)
    credits, data = db.execute(
        select(func.coalesce(func.sum(UsageEvent.credits), 0), func.coalesce(func.sum(UsageEvent.data_bytes), 0))
        .where(UsageEvent.created_at >= start)).one()
    messages = db.execute(select(ChatMessage.meta).where(ChatMessage.role == "assistant")).scalars().all()
    by_ai = sum(1 for m in messages if (m or {}).get("ai_mode") == "ollama")
    top = db.execute(
        select(Service.service_name, func.count(Conversation.conversation_id).label("n"))
        .join(Conversation, Conversation.service_id == Service.service_id)
        .group_by(Service.service_name).order_by(func.count(Conversation.conversation_id).desc()).limit(5)).all()
    return DashboardOut(
        users=db.scalar(select(func.count()).select_from(User)) or 0,
        new_users_7d=db.scalar(select(func.count()).select_from(User).where(User.created_at >= week - timedelta(days=7))) or 0,
        blocked_users=db.scalar(select(func.count()).select_from(UserProfile).where(UserProfile.is_blocked.is_(True))) or 0,
        conversations=db.scalar(select(func.count()).select_from(Conversation)) or 0,
        messages=db.scalar(select(func.count()).select_from(ChatMessage)) or 0,
        checklists_todo=db.scalar(select(func.count()).select_from(Checklist).where(Checklist.status == "todo")) or 0,
        checklists_done=db.scalar(select(func.count()).select_from(Checklist).where(Checklist.status == "done")) or 0,
        documents=db.scalar(select(func.count()).select_from(GovDocument)) or 0,
        questions_unanswered=db.scalar(select(func.count()).select_from(QAQuestion).where(QAQuestion.answer.is_(None))) or 0,
        contact_unread=db.scalar(select(func.count()).select_from(ContactMessage).where(ContactMessage.is_read.is_(False))) or 0,
        credits_used_month=int(credits), data_used_month_bytes=int(data),
        answers_by_ai=by_ai, answers_by_fallback=len(messages) - by_ai,
        ollama_online=llm.is_available(), translation_provider=translation_provider(),
        top_services=[{"service": n, "conversations": c} for n, c in top])


# USERS

def _user_row(db, u: User) -> UserRow:
    p = usage.get_profile(db, u)
    s = usage.usage_summary(db, u)
    convs = db.scalar(select(func.count()).select_from(Conversation).where(Conversation.user_id == u.user_id)) or 0
    return UserRow(
        user_id=u.user_id, full_name=u.full_name, email=u.email, role=u.role,
        plan=p.plan.name if p.plan else None, is_blocked=p.is_blocked, credits_used=s["credits_used"],
        credits_limit=s["credits_limit"], data_used_bytes=s["data_used_bytes"], conversations=convs,
        last_active_at=p.last_active_at, created_at=u.created_at)


def _user_detail(db, u: User) -> UserDetail:
    p = usage.get_profile(db, u)
    s = usage.usage_summary(db, u)
    base = _user_row(db, u).model_dump()
    convs = db.execute(
        select(Conversation, func.count(ChatMessage.message_id))
        .outerjoin(ChatMessage, ChatMessage.conversation_id == Conversation.conversation_id)
        .where(Conversation.user_id == u.user_id).group_by(Conversation.conversation_id)
        .order_by(Conversation.updated_at.desc()).limit(100)).all()
    return UserDetail(
        **base, plan_id=p.plan_id, credits_override=p.credits_override, daily_limit_override=p.daily_limit_override,
        data_limit_mb_override=p.data_limit_mb_override, daily_limit=s["daily_limit"],
        data_limit_bytes=s["data_limit_bytes"], messages_today=s["messages_today"], admin_note=p.admin_note,
        checklists=db.scalar(select(func.count()).select_from(Checklist).where(Checklist.user_id == u.user_id)) or 0,
        conversation_list=[AdminConversationRow(conversation_id=c.conversation_id, title=c.title, messages=n,
                                                updated_at=c.updated_at) for c, n in convs])


@router.get("/users", response_model=ListResponse[UserRow])
def list_users(db: DbSession, page: PageParams = Depends(), q: str | None = Query(None, max_length=100)):
    stmt = select(User)
    if q:
        stmt = stmt.where(User.email.icontains(q, autoescape=True) | User.full_name.icontains(q, autoescape=True))
    total = _count(db, stmt)
    rows = db.scalars(stmt.order_by(User.user_id.desc()).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[_user_row(db, u) for u in rows], total=total)


@router.get("/users/{user_id}", response_model=UserDetail, responses=NOT_FOUND)
def get_user(db: DbSession, user_id: int = Path(ge=1)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("user_not_found", f"User {user_id} was not found.")
    return _user_detail(db, user)


@router.patch("/users/{user_id}", response_model=UserDetail, responses=NOT_FOUND)
def update_user(body: UserPatch, db: DbSession, admin: AdminUser, user_id: int = Path(ge=1)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("user_not_found", f"User {user_id} was not found.")
    changes = body.model_dump(exclude_unset=True)
    if user.user_id == admin.user_id and (changes.get("is_blocked") or changes.get("role") == "citizen"):
        raise ApiError(400, "cannot_lock_yourself_out", "You cannot block or demote your own account.")
    profile = usage.get_profile(db, user)
    if "plan_id" in changes and changes["plan_id"] is not None and db.get(Plan, changes["plan_id"]) is None:
        raise not_found("plan_not_found", f"Plan {changes['plan_id']} was not found.")
    if "role" in changes and changes["role"]:
        user.role = changes.pop("role")
    changes.pop("role", None)
    for key, value in changes.items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return _user_detail(db, user)


@router.get("/users/{user_id}/conversations/{conversation_id}", response_model=ConversationDetail, responses=NOT_FOUND)
def read_user_conversation(db: DbSession, user_id: int = Path(ge=1), conversation_id: int = Path(ge=1)):
    """Admins can read a user's saved chat (for support and misuse checks)."""
    from app.routers.chat import summary_out
    from app.schemas.chat import MessageOut
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user_id:
        raise not_found("conversation_not_found", f"Conversation {conversation_id} was not found.")
    return ConversationDetail(**summary_out(db, conv).model_dump(),
                              messages=[MessageOut.model_validate(m) for m in conv.messages])


@router.delete("/users/{user_id}", response_model=Message, responses=NOT_FOUND)
def delete_user(db: DbSession, admin: AdminUser, user_id: int = Path(ge=1)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("user_not_found", f"User {user_id} was not found.")
    if user.user_id == admin.user_id:
        raise ApiError(400, "cannot_lock_yourself_out", "You cannot delete your own account.")
    db.delete(user)
    db.commit()
    return Message(message="User deleted.")


# PLANS

def _plan_out(db, p: Plan) -> PlanOut:
    n = db.scalar(select(func.count()).select_from(UserProfile).where(UserProfile.plan_id == p.plan_id)) or 0
    return PlanOut(plan_id=p.plan_id, name=p.name, description=p.description, monthly_credits=p.monthly_credits,
                   daily_message_limit=p.daily_message_limit, data_limit_mb=p.data_limit_mb,
                   price_label=p.price_label, is_default=p.is_default, users=n)


def _apply_plan(db, plan: Plan, body: PlanBody) -> None:
    for key, value in body.model_dump().items():
        setattr(plan, key, value)
    if body.is_default:
        db.query(Plan).filter(Plan.plan_id != (plan.plan_id or -1)).update({"is_default": False})


@router.get("/plans", response_model=ListResponse[PlanOut])
def list_plans(db: DbSession):
    rows = db.scalars(select(Plan).order_by(Plan.plan_id)).all()
    return ListResponse(items=[_plan_out(db, p) for p in rows], total=len(rows))


@router.post("/plans", response_model=PlanOut, status_code=201)
def create_plan(body: PlanBody, db: DbSession):
    if db.scalar(select(Plan).where(func.lower(Plan.name) == body.name.lower())):
        raise ApiError(409, "plan_exists", "A plan with this name already exists.")
    plan = Plan()
    db.add(plan)
    _apply_plan(db, plan, body)
    db.commit()
    return _plan_out(db, plan)


@router.put("/plans/{plan_id}", response_model=PlanOut, responses=NOT_FOUND)
def update_plan(body: PlanBody, db: DbSession, plan_id: int = Path(ge=1)):
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise not_found("plan_not_found", f"Plan {plan_id} was not found.")
    clash = db.scalar(select(Plan).where(func.lower(Plan.name) == body.name.lower(), Plan.plan_id != plan_id))
    if clash:
        raise ApiError(409, "plan_exists", "A plan with this name already exists.")
    _apply_plan(db, plan, body)
    db.commit()
    return _plan_out(db, plan)


@router.delete("/plans/{plan_id}", response_model=Message, responses=NOT_FOUND)
def delete_plan(db: DbSession, plan_id: int = Path(ge=1)):
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise not_found("plan_not_found", f"Plan {plan_id} was not found.")
    if plan.is_default:
        raise ApiError(409, "default_plan", "The default plan cannot be deleted. Make another plan the default first.")
    db.delete(plan)
    db.commit()
    return Message(message="Plan deleted. Its users now use the default plan.")


# FEATURE LOCKS

@router.get("/features", response_model=ListResponse[FeatureAdmin])
def admin_features(db: DbSession):
    rows = db.scalars(select(FeatureFlag).order_by(FeatureFlag.key)).all()
    return ListResponse(items=[FeatureAdmin(key=f.key, label=f.label, description=f.description,
                                            is_enabled=f.is_enabled, updated_at=f.updated_at) for f in rows],
                        total=len(rows))


@router.patch("/features/{key}", response_model=FeatureAdmin, responses=NOT_FOUND)
def set_feature(key: str, body: FeaturePatch, db: DbSession):
    flag = db.get(FeatureFlag, key)
    if flag is None:
        raise not_found("feature_not_found", f"Feature '{key}' was not found.")
    flag.is_enabled = body.is_enabled
    flag.updated_at = utcnow()
    db.commit()
    return FeatureAdmin(key=flag.key, label=flag.label, description=flag.description,
                        is_enabled=flag.is_enabled, updated_at=flag.updated_at)


# ALLOWED SOURCES (kept private: not shown on the public site)

def _source_out(s: SourceDomain) -> SourceOut:
    return SourceOut(source_id=s.source_id, name=s.name, domain=s.domain, start_url=s.start_url,
                     is_enabled=s.is_enabled, last_synced_at=s.last_synced_at, last_sync_note=s.last_sync_note)


def _check_start_url(body: SourceBody) -> None:
    """The start page must belong to the source's own domain."""
    if body.start_url:
        host = (urlparse(body.start_url).hostname or "").lower()
        if urlparse(body.start_url).scheme not in ("http", "https") or not (host == body.domain or host.endswith("." + body.domain)):
            raise ApiError(400, "bad_start_url", "The start page must be an http(s) address on the same website.")


@router.get("/sources", response_model=ListResponse[SourceOut])
def list_sources(db: DbSession):
    rows = db.scalars(select(SourceDomain).order_by(SourceDomain.name)).all()
    return ListResponse(items=[_source_out(s) for s in rows], total=len(rows))


@router.post("/sources", response_model=SourceOut, status_code=201)
def add_source(body: SourceBody, db: DbSession):
    _check_start_url(body)
    if db.scalar(select(SourceDomain).where(SourceDomain.domain == body.domain)):
        raise ApiError(409, "source_exists", "This website is already in the list.")
    s = SourceDomain(**body.model_dump())
    db.add(s)
    db.commit()
    return _source_out(s)


@router.put("/sources/{source_id}", response_model=SourceOut, responses=NOT_FOUND)
def update_source(body: SourceBody, db: DbSession, source_id: int = Path(ge=1)):
    s = db.get(SourceDomain, source_id)
    if s is None:
        raise not_found("source_not_found", f"Source {source_id} was not found.")
    _check_start_url(body)
    for key, value in body.model_dump().items():
        setattr(s, key, value)
    db.commit()
    return _source_out(s)


@router.delete("/sources/{source_id}", response_model=Message, responses=NOT_FOUND)
def delete_source(db: DbSession, source_id: int = Path(ge=1)):
    s = db.get(SourceDomain, source_id)
    if s is None:
        raise not_found("source_not_found", f"Source {source_id} was not found.")
    db.delete(s)
    db.commit()
    return Message(message="Source removed.")


def _sync_one(db, s: SourceDomain) -> SyncResult:
    try:
        r = gov_fetch.sync_source(db, s)
    except gov_fetch.FetchError as exc:
        s.last_synced_at = utcnow()
        s.last_sync_note = f"Failed: {exc}"[:300]
        db.commit()
        return SyncResult(source=s.name, page=False, added=0, skipped=0, errors=[str(exc)])
    db.commit()
    return SyncResult(source=s.name, **r)


@router.post("/sources/{source_id}/sync", response_model=SyncResult, responses=NOT_FOUND)
def sync_source(db: DbSession, source_id: int = Path(ge=1)):
    """Read the source's start page and download the documents it links to."""
    s = db.get(SourceDomain, source_id)
    if s is None:
        raise not_found("source_not_found", f"Source {source_id} was not found.")
    if not s.is_enabled:
        raise ApiError(409, "source_disabled", "Switch this website on before syncing it.")
    return _sync_one(db, s)


@router.post("/sources-sync-all", response_model=ListResponse[SyncResult])
def sync_all_sources(db: DbSession):
    rows = db.scalars(select(SourceDomain).where(SourceDomain.is_enabled.is_(True)).order_by(SourceDomain.name)).all()
    items = [_sync_one(db, s) for s in rows]
    return ListResponse(items=items, total=len(items))


# Q&A MODERATION

def _qa_row(q: QAQuestion) -> QAAdminRow:
    return QAAdminRow(question_id=q.question_id, author_name=q.author_name, question=q.question, answer=q.answer,
                      is_visible=q.is_visible, created_at=q.created_at, answered_at=q.answered_at)


@router.get("/qa", response_model=ListResponse[QAAdminRow])
def admin_qa(db: DbSession, page: PageParams = Depends(), unanswered: bool = False):
    stmt = select(QAQuestion)
    if unanswered:
        stmt = stmt.where(QAQuestion.answer.is_(None))
    total = _count(db, stmt)
    rows = db.scalars(stmt.order_by(QAQuestion.created_at.desc()).limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[_qa_row(q) for q in rows], total=total)


@router.patch("/qa/{question_id}", response_model=QAAdminRow, responses=NOT_FOUND)
def answer_question(body: QAAnswer, db: DbSession, question_id: int = Path(ge=1)):
    q = db.get(QAQuestion, question_id)
    if q is None:
        raise not_found("question_not_found", f"Question {question_id} was not found.")
    changes = body.model_dump(exclude_unset=True)
    if "answer" in changes:
        text = (changes["answer"] or "").strip()
        q.answer, q.answered_at = (text or None), (utcnow() if text else None)
    if changes.get("is_visible") is not None:
        q.is_visible = changes["is_visible"]
    db.commit()
    return _qa_row(q)


@router.delete("/qa/{question_id}", response_model=Message, responses=NOT_FOUND)
def delete_question(db: DbSession, question_id: int = Path(ge=1)):
    q = db.get(QAQuestion, question_id)
    if q is None:
        raise not_found("question_not_found", f"Question {question_id} was not found.")
    db.delete(q)
    db.commit()
    return Message(message="Question deleted.")


# CONTACT MESSAGES

@router.get("/messages", response_model=ListResponse[ContactRow])
def contact_messages(db: DbSession, page: PageParams = Depends()):
    total = db.scalar(select(func.count()).select_from(ContactMessage)) or 0
    rows = db.scalars(select(ContactMessage).order_by(ContactMessage.created_at.desc())
                      .limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[ContactRow(contact_id=m.contact_id, name=m.name, email=m.email, message=m.message,
                                          is_read=m.is_read, created_at=m.created_at) for m in rows], total=total)


@router.patch("/messages/{contact_id}/read", response_model=Message, responses=NOT_FOUND)
def mark_read(db: DbSession, contact_id: int = Path(ge=1)):
    m = db.get(ContactMessage, contact_id)
    if m is None:
        raise not_found("message_not_found", f"Message {contact_id} was not found.")
    m.is_read = True
    db.commit()
    return Message(message="Marked as read.")


@router.delete("/messages/{contact_id}", response_model=Message, responses=NOT_FOUND)
def delete_message(db: DbSession, contact_id: int = Path(ge=1)):
    m = db.get(ContactMessage, contact_id)
    if m is None:
        raise not_found("message_not_found", f"Message {contact_id} was not found.")
    db.delete(m)
    db.commit()
    return Message(message="Message deleted.")
