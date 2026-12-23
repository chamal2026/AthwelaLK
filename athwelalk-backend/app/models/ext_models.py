"""Tables added for the chat, checklist, document, plan and admin features.

They use the same Base as pg_models.py, so init_model() creates them next to Kasun's tables.
Kasun's tables are not changed: anything extra about a user lives in user_profiles.
"""
from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer,
    String, Text, func,
)
from sqlalchemy.orm import relationship

from app.db.postgresDB import Base
from app.models.pg_models import User  # noqa: F401  (makes sure "users" exists first)


# PLANS, CREDITS AND FEATURES

class Plan(Base):
    __tablename__ = "plans"

    plan_id = Column(Integer, primary_key=True)
    name = Column(String(50), nullable=False, unique=True)
    description = Column(Text)
    monthly_credits = Column(Integer, nullable=False, server_default="100")
    daily_message_limit = Column(Integer, nullable=False, server_default="30")
    data_limit_mb = Column(Integer, nullable=False, server_default="50")
    price_label = Column(String(50), nullable=False, server_default="Free")
    is_default = Column(Boolean, nullable=False, server_default="false")
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class UserProfile(Base):
    """Plan, limits and status of one user. Created when the user registers."""
    __tablename__ = "user_profiles"

    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    plan_id = Column(Integer, ForeignKey("plans.plan_id", ondelete="SET NULL"))
    is_blocked = Column(Boolean, nullable=False, server_default="false")
    credits_override = Column(Integer)            # NULL = use the plan's value
    daily_limit_override = Column(Integer)
    data_limit_mb_override = Column(Integer)
    admin_note = Column(Text)
    last_active_at = Column(DateTime)

    user = relationship("User")
    plan = relationship("Plan")


class UsageEvent(Base):
    """One billable action: a chat message, a live fetch, a download."""
    __tablename__ = "usage_events"

    event_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    kind = Column(String(30), nullable=False)
    credits = Column(Integer, nullable=False, server_default="0")
    data_bytes = Column(BigInteger, nullable=False, server_default="0")
    detail = Column(String(255))
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    key = Column(String(50), primary_key=True)
    label = Column(String(100), nullable=False)
    description = Column(String(255))
    is_enabled = Column(Boolean, nullable=False, server_default="true")
    updated_at = Column(DateTime, nullable=False, server_default=func.now())


# GOVERNMENT DOCUMENTS (local document store)

class SourceDomain(Base):
    """Official websites the system may download documents from."""
    __tablename__ = "source_domains"

    source_id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    domain = Column(String(150), nullable=False, unique=True)
    is_enabled = Column(Boolean, nullable=False, server_default="true")
    start_url = Column(String(500))              # the page the "Sync" button reads first
    last_synced_at = Column(DateTime)
    last_sync_note = Column(String(300))


class GovDocument(Base):
    __tablename__ = "gov_documents"

    document_id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    category = Column(String(60))                 # form, guide, notice, certificate ...
    source_name = Column(String(150))
    source_url = Column(String(500))              # where it came from (for refresh and "official page")
    file_name = Column(String(255))
    file_path = Column(String(500))               # relative to STORAGE_DIR; NULL = link only
    mime_type = Column(String(100))
    size_bytes = Column(BigInteger, nullable=False, server_default="0")
    content_text = Column(Text)                   # extracted text used for search
    content_hash = Column(String(64))
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"))
    is_published = Column(Boolean, nullable=False, server_default="true")
    last_verified_date = Column(Date)
    fetched_at = Column(DateTime)
    refresh_hours = Column(Integer)               # NULL = never refresh automatically
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class FormGuide(Base):
    """'How to fill' steps for a form or document."""
    __tablename__ = "form_guides"

    guide_id = Column(Integer, primary_key=True)
    form_id = Column(Integer, ForeignKey("forms.form_id", ondelete="CASCADE"))
    document_id = Column(Integer, ForeignKey("gov_documents.document_id", ondelete="CASCADE"))
    title = Column(String(200), nullable=False)
    steps = Column(Text, nullable=False)          # one step per line
    tips = Column(Text)


# CHAT HISTORY

class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False, server_default="New chat")
    language = Column(String(5), nullable=False, server_default="en")
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"))
    scenario = Column(String(50))
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now())

    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan",
                            order_by="ChatMessage.message_id")
    service = relationship("Service")


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (CheckConstraint("role IN ('user', 'assistant')", name="chat_messages_role_check"),)

    message_id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
                             nullable=False)
    role = Column(String(10), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=False, default=list)     # [{kind, title, url, document_id}]
    suggestions = Column(JSON, nullable=False, default=list) # quick-reply chips
    meta = Column(JSON, nullable=False, default=dict)        # ai_mode, language ...
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    conversation = relationship("Conversation", back_populates="messages")


# CHECKLISTS CREATED FROM A CONVERSATION

class Checklist(Base):
    __tablename__ = "checklists"
    __table_args__ = (CheckConstraint("status IN ('todo', 'done')", name="checklists_status_check"),)

    checklist_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(Integer, ForeignKey("conversations.conversation_id", ondelete="SET NULL"))
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"))
    title = Column(String(200), nullable=False)
    summary = Column(Text)
    status = Column(String(10), nullable=False, server_default="todo")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now())
    completed_at = Column(DateTime)

    items = relationship("ChecklistItem", back_populates="checklist", cascade="all, delete-orphan",
                         order_by="ChecklistItem.sort_order")


class ChecklistItem(Base):
    __tablename__ = "checklist_items"

    item_id = Column(Integer, primary_key=True)
    checklist_id = Column(Integer, ForeignKey("checklists.checklist_id", ondelete="CASCADE"), nullable=False)
    sort_order = Column(Integer, nullable=False, server_default="0")
    text = Column(String(255), nullable=False)
    where_to_get = Column(Text)
    document_id = Column(Integer, ForeignKey("gov_documents.document_id", ondelete="SET NULL"))
    form_url = Column(String(500))
    fill_guide = Column(Text)
    is_done = Column(Boolean, nullable=False, server_default="false")

    checklist = relationship("Checklist", back_populates="items")
    document = relationship("GovDocument")


# Q&A AND CONTACT

class QAQuestion(Base):
    __tablename__ = "qa_questions"

    question_id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"))
    author_name = Column(String(100), nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text)
    answered_at = Column(DateTime)
    is_visible = Column(Boolean, nullable=False, server_default="true")
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    contact_id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(250), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, nullable=False, server_default="false")
    created_at = Column(DateTime, nullable=False, server_default=func.now())


Index("idx_user_profiles_plan", UserProfile.plan_id)
Index("idx_usage_events_user_time", UsageEvent.user_id, UsageEvent.created_at)
Index("idx_gov_documents_service", GovDocument.service_id)
Index("idx_conversations_user", Conversation.user_id, Conversation.updated_at)
Index("idx_chat_messages_conversation", ChatMessage.conversation_id)
Index("idx_checklists_user_status", Checklist.user_id, Checklist.status)
Index("idx_checklist_items_checklist", ChecklistItem.checklist_id)
Index("idx_qa_questions_visible", QAQuestion.is_visible, QAQuestion.created_at)

__all__ = [
    "Plan", "UserProfile", "UsageEvent", "FeatureFlag", "SourceDomain", "GovDocument", "FormGuide",
    "Conversation", "ChatMessage", "Checklist", "ChecklistItem", "QAQuestion", "ContactMessage",
]
