"""The AI chat: conversations, messages and 'create checklist'. Needs sign-in."""
from fastapi import APIRouter, Depends, Path
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, feature_required
from app.core.errors import ApiError, not_found
from app.core.timeutil import utcnow
from app.models.ext_models import ChatMessage, Checklist, Conversation
from app.schemas.chat import (
    ConversationDetail, ConversationSummary, MessageOut, NewMessage, RenameRequest, SendResult,
)
from app.schemas.checklist import ChecklistDetail
from app.schemas.common import UNAUTHORIZED, FORBIDDEN, NOT_FOUND, ListResponse, Message
from app.routers.checklists import detail_out
from app.services import chat_service, checklist_service, usage

router = APIRouter(prefix="/chat", tags=["AI chat"], responses={**UNAUTHORIZED, **FORBIDDEN},
                   dependencies=[Depends(feature_required("chat"))])


def get_owned(db, user, conversation_id: int) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.user_id:
        raise not_found("conversation_not_found", "This conversation was not found.")
    return conv


def summary_out(db, conv: Conversation) -> ConversationSummary:
    last = db.scalar(select(ChatMessage).where(ChatMessage.conversation_id == conv.conversation_id)
                     .order_by(ChatMessage.message_id.desc()).limit(1))
    checklist_id = db.scalar(select(Checklist.checklist_id).where(Checklist.conversation_id == conv.conversation_id))
    return ConversationSummary(
        conversation_id=conv.conversation_id, title=conv.title, language=conv.language,
        preview=(last.content[:90] if last else None), checklist_id=checklist_id,
        created_at=conv.created_at, updated_at=conv.updated_at)


@router.get("/conversations", response_model=ListResponse[ConversationSummary])
def list_conversations(user: CurrentUser, db: DbSession):
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.user_id)
                      .order_by(Conversation.updated_at.desc(), Conversation.conversation_id.desc())).all()
    return ListResponse(items=[summary_out(db, c) for c in rows], total=len(rows))


@router.post("/conversations", response_model=ConversationSummary, status_code=201)
def new_conversation(user: CurrentUser, db: DbSession):
    now = utcnow()
    conv = Conversation(user_id=user.user_id, title="New chat", language=user.language, created_at=now, updated_at=now)
    db.add(conv)
    db.commit()
    return summary_out(db, conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail, responses=NOT_FOUND)
def get_conversation(user: CurrentUser, db: DbSession, conversation_id: int = Path(ge=1)):
    conv = get_owned(db, user, conversation_id)
    base = summary_out(db, conv).model_dump()
    return ConversationDetail(**base, messages=[MessageOut.model_validate(m) for m in conv.messages])


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary, responses=NOT_FOUND)
def rename_conversation(body: RenameRequest, user: CurrentUser, db: DbSession, conversation_id: int = Path(ge=1)):
    conv = get_owned(db, user, conversation_id)
    conv.title = body.title.strip()
    db.commit()
    return summary_out(db, conv)


@router.delete("/conversations/{conversation_id}", response_model=Message, responses=NOT_FOUND)
def delete_conversation(user: CurrentUser, db: DbSession, conversation_id: int = Path(ge=1)):
    conv = get_owned(db, user, conversation_id)
    if db.scalar(select(Checklist.checklist_id).where(Checklist.conversation_id == conv.conversation_id)):
        raise ApiError(409, "conversation_has_checklist", "This chat has a checklist. Delete the checklist first.")
    db.delete(conv)
    db.commit()
    return Message(message="Conversation deleted.")


def _send(db, user, conv: Conversation, body: NewMessage) -> SendResult:
    usage.check_can_chat(db, user)
    result = chat_service.send_message(db, user, conv, body.content.strip(), body.language_hint)
    db.commit()
    db.refresh(conv)
    return SendResult(conversation=summary_out(db, conv),
                      user_message=MessageOut.model_validate(result["user_message"]),
                      assistant_message=MessageOut.model_validate(result["assistant_message"]),
                      usage=usage.usage_summary(db, user))


@router.post("/messages", response_model=SendResult, status_code=201)
def send_in_new_or_existing(body: NewMessage, user: CurrentUser, db: DbSession):
    """Send a message. Without conversation_id a new conversation is started."""
    if body.conversation_id:
        conv = get_owned(db, user, body.conversation_id)
    else:
        now = utcnow()
        conv = Conversation(user_id=user.user_id, title="New chat", language=user.language, created_at=now, updated_at=now)
        db.add(conv)
        db.flush()
    return _send(db, user, conv, body)


@router.post("/conversations/{conversation_id}/messages", response_model=SendResult, status_code=201,
             responses=NOT_FOUND)
def send_message(body: NewMessage, user: CurrentUser, db: DbSession, conversation_id: int = Path(ge=1)):
    return _send(db, user, get_owned(db, user, conversation_id), body)


@router.post("/conversations/{conversation_id}/checklist", response_model=ChecklistDetail, status_code=201,
             responses=NOT_FOUND, dependencies=[Depends(feature_required("checklists"))])
def create_checklist(user: CurrentUser, db: DbSession, conversation_id: int = Path(ge=1)):
    """The 'Create Checklist' button: build a checklist from this conversation."""
    conv = get_owned(db, user, conversation_id)
    cl = checklist_service.create_from_conversation(db, user, conv)
    db.commit()
    return detail_out(db, cl)
