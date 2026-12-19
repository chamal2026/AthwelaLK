"""Q&A page: anyone can read the questions; people can post a question; admins answer."""
import time

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select

from app.core.deps import DbSession, OptionalUser, feature_required
from app.core.errors import ApiError
from app.core.pagination import PageParams
from app.core.timeutil import utcnow
from app.models.ext_models import ContactMessage, QAQuestion
from app.schemas.common import ListResponse, Message
from app.schemas.qa import ContactCreate, QuestionCreate, QuestionOut

router = APIRouter(tags=["Q&A and contact"])

_recent: dict[str, list[float]] = {}          # tiny spam brake: 5 posts per hour per address


def _spam_check(key: str) -> None:
    now = time.monotonic()
    posts = [t for t in _recent.get(key, []) if now - t < 3600]
    if len(posts) >= 5:
        raise ApiError(429, "too_many_posts", "You have posted several times already. Please try again later.")
    _recent[key] = posts + [now]


@router.get("/qa", response_model=ListResponse[QuestionOut], dependencies=[Depends(feature_required("qa"))])
def list_questions(db: DbSession, page: PageParams = Depends(), q: str | None = Query(None, max_length=100),
                   answered: bool | None = None):
    stmt = select(QAQuestion).where(QAQuestion.is_visible.is_(True))
    if q:
        stmt = stmt.where(or_(QAQuestion.question.icontains(q, autoescape=True), QAQuestion.answer.icontains(q, autoescape=True)))
    if answered is True:
        stmt = stmt.where(QAQuestion.answer.is_not(None))
    if answered is False:
        stmt = stmt.where(QAQuestion.answer.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(QAQuestion.created_at.desc(), QAQuestion.question_id.desc())
                      .limit(page.limit).offset(page.offset)).all()
    return ListResponse(items=[QuestionOut.model_validate(r, from_attributes=True) for r in rows], total=total)


@router.post("/qa", response_model=QuestionOut, status_code=201, dependencies=[Depends(feature_required("qa"))])
def ask_question(body: QuestionCreate, request: Request, user: OptionalUser, db: DbSession):
    name = user.full_name if user else (body.author_name or "").strip()
    if not name:
        raise ApiError(422, "name_required", "Please enter your name, or sign in.")
    _spam_check(f"qa:{user.user_id if user else request.client.host if request.client else 'x'}")
    item = QAQuestion(user_id=user.user_id if user else None, author_name=name, question=body.question.strip(),
                      created_at=utcnow())
    db.add(item)
    db.commit()
    return QuestionOut.model_validate(item, from_attributes=True)


@router.post("/contact", response_model=Message, status_code=201)
def send_contact(body: ContactCreate, request: Request, db: DbSession):
    _spam_check(f"contact:{request.client.host if request.client else 'x'}")
    db.add(ContactMessage(name=body.name.strip(), email=body.email.strip(), message=body.message.strip(), created_at=utcnow()))
    db.commit()
    return Message(message="Thank you. Your message has been sent.")
