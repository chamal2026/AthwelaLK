"""Turn a conversation into a checklist, and keep its progress."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.timeutil import utcnow
from app.i18n import localized
from app.models.ext_models import Checklist, ChecklistItem, Conversation, FormGuide, GovDocument
from app.models.pg_models import Form, Service, User
from app.services import chat_service, llm, rag

GENERIC_GUIDE = """1. Download or print the form and read the instructions on the first page.
2. Fill it in clearly in block letters with black ink, or type it if the form can be filled on screen.
3. Write your name, date of birth and address exactly as they appear on your birth certificate or ID card.
4. Leave a field empty only if it says optional. Write N/A if it does not apply to you.
5. Sign and date where asked, and attach the copies the form lists.
6. Check everything once more, then submit it at the office or website shown for this service.
Always follow the instructions printed on the official form."""

LIST_LINE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.+?)\s*$")


def progress(cl: Checklist) -> dict:
    total = len(cl.items)
    done = sum(1 for i in cl.items if i.is_done)
    return {"total": total, "done": done, "left": total - done,
            "percent": round(100 * done / total) if total else 0}


def _guide_for(db: Session, *, form_id: int | None = None, document: GovDocument | None = None) -> str:
    if form_id:
        guide = db.scalar(select(FormGuide).where(FormGuide.form_id == form_id))
        if guide:
            return guide.steps + (f"\nTip: {guide.tips}" if guide.tips else "")
    if document:
        guide = db.scalar(select(FormGuide).where(FormGuide.document_id == document.document_id))
        if guide:
            return guide.steps + (f"\nTip: {guide.tips}" if guide.tips else "")
        if document.content_text and len(document.content_text) > 300 and llm.is_available():
            try:
                text = llm.chat([
                    {"role": "system", "content": "Explain in 5 to 7 short numbered steps, in plain English, how a "
                     "citizen fills in this government form. Use only the form text. Do not invent fields."},
                    {"role": "user", "content": document.content_text[:4000]},
                ], timeout=40)
                if text:
                    return text
            except llm.LLMUnavailable:
                pass
    return GENERIC_GUIDE


def _summary(db: Session, conv: Conversation, service: Service | None) -> str:
    first = next((m for m in conv.messages if m.role == "user"), None)
    last = next((m for m in reversed(conv.messages) if m.role == "assistant"), None)
    lines = []
    if first:
        lines.append(f"You asked: \"{first.content[:160]}\"")
    if service:
        lines.append(f"Athwela AI matched this to {service.service_name} ({service.department.department_name}).")
        if service.processing_days is not None:
            lines.append(f"Typical processing time: about {service.processing_days} days.")
        lines.append(f"Official source: {service.official_source_url or 'not listed'}"
                     f" (last verified: {service.last_verified_date or 'not yet verified'}).")
    elif last:
        lines.append("Key points from the answer: " + re.sub(r"\s+", " ", last.content)[:300])
    return "\n".join(lines)


def create_from_conversation(db: Session, user: User, conv: Conversation) -> Checklist:
    if db.scalar(select(Checklist).where(Checklist.conversation_id == conv.conversation_id)):
        raise ApiError(409, "checklist_exists", "A checklist was already created from this conversation.")
    lang = conv.language
    service = db.get(Service, conv.service_id) if conv.service_id else None
    if service is None and conv.messages:
        sid = rag.best_service(db, " ".join((m.meta or {}).get("en") or m.content for m in conv.messages if m.role == "user"))
        service = db.get(Service, sid) if sid else None

    items: list[dict] = []
    if service:
        scenarios = {r.scenario for r in chat_service._requirements(db, service.service_id, None)}
        scenario = conv.scenario if conv.scenario in scenarios else ("general" if "general" in scenarios else (sorted(scenarios)[0] if scenarios else None))
        for r in chat_service._requirements(db, service.service_id, scenario):
            q = r.requirement
            suffix = "" if r.is_mandatory else " (if it applies)"
            where = localized(q, "how_to_obtain", lang) or "See the official source for this service."
            if q.official_source_url:
                where += f"\nSource: {q.official_source_url}"
            items.append({"text": localized(q, "title", lang) + suffix, "where_to_get": where})
        for f in db.scalars(select(Form).where(Form.service_id == service.service_id)):
            items.append({"text": f"Complete the form: {localized(f, 'form_name', lang)}", "form_url": f.form_url,
                          "where_to_get": f"Download it from {f.form_url}", "fill_guide": _guide_for(db, form_id=f.form_id)})
        for d in db.scalars(select(GovDocument).where(GovDocument.service_id == service.service_id, GovDocument.is_published.is_(True))):
            item = {"text": f"Download: {d.title}", "document_id": d.document_id, "form_url": d.source_url,
                    "where_to_get": "Download it from the chat or from the official page.",
                    "fill_guide": _guide_for(db, document=d)}
            items.append(item)
        title = service.service_name if scenario in (None, "general") else f"{service.service_name} - {chat_service.scenario_label(scenario)}"
        conv.service_id, conv.scenario = service.service_id, scenario
    else:
        for m in reversed(conv.messages):
            if m.role != "assistant":
                continue
            for line in m.content.splitlines():
                hit = LIST_LINE.match(line)
                if hit:
                    items.append({"text": re.sub(r"\*\*", "", hit.group(1))[:250], "where_to_get": None})
            if items:
                break
        first = next((m.content for m in conv.messages if m.role == "user"), "My checklist")
        clean = re.sub(r"\s+", " ", first)[:60]
        title = f"Checklist: {clean}"
    if not items:
        raise ApiError(422, "nothing_to_checklist", "Ask me about a service first, then create a checklist from the answer.")

    now = utcnow()
    cl = Checklist(user_id=user.user_id, conversation_id=conv.conversation_id, service_id=service.service_id if service else None,
                   title=title[:200], summary=_summary(db, conv, service), status="todo", created_at=now, updated_at=now)
    for n, data in enumerate(items):
        cl.items.append(ChecklistItem(sort_order=n, text=data["text"][:255], where_to_get=data.get("where_to_get"),
                                      document_id=data.get("document_id"), form_url=data.get("form_url"),
                                      fill_guide=data.get("fill_guide")))
    db.add(cl)
    db.flush()
    return cl
