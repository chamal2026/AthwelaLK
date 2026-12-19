"""The chat engine: one user message in, one assistant message out.

Steps for every message
  1. Find the language (Sinhala / Tamil / English) and translate the question to English.
  2. Work out which service the conversation is about and which situation (first time, renewal ...).
  3. Look up facts in the knowledge base and the stored documents (RAG), refreshing stale
     documents from their official website when allowed.
  4. Ask Ollama (Llama 3.2) to write the answer from those facts and the full conversation so far.
     If Ollama is not running, a built-in writer answers from the same facts, so the chat keeps working.
  5. Translate the answer back into the user's language, save both messages, record credits.
"""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import feature_enabled
from app.core.timeutil import utcnow
from app.i18n import localized
from app.models.ext_models import ChatMessage, Checklist, Conversation, GovDocument
from app.models.pg_models import Form, Office, Service, ServiceRequirement, User
from app.services import gov_fetch, llm, rag, translate, usage
from app.services.lang_detect import detect_language

HISTORY_TURNS = 10
SCENARIO_WORDS = {
    "renewal": ("renew", "renewal", "expired", "expiry", "extend"),
    "lost_or_damaged": ("lost", "damaged", "stolen", "replace", "replacement", "duplicate"),
    "first_time": ("first", "new ", "never had", "apply for a new", "first time"),
}
SYSTEM_PROMPT = """You are Athwela AI, a friendly assistant that helps Sri Lankan citizens find the documents, \
forms and steps they need for government services.

Rules:
- Write clear, plain English in short paragraphs or short numbered lists.
- For requirements, fees, forms, offices and contact details, use ONLY the CONTEXT below. If the context does \
not cover the question, say you are not sure and suggest checking the official website or visiting the office.
- If you need one more detail to give the right list (for example first-time application or renewal), ask one \
short question.
- When a form or document is in the context, name it and say what to do next (download it, fill it, where to submit).
- Mention the official source when you give requirements.
- Never ask for ID numbers, passwords or bank details. Do not give legal advice.
- When the person has what they need, tell them they can press "Create Checklist" to save the steps."""


def scenario_label(scenario: str | None) -> str:
    return (scenario or "general").replace("_", " ").capitalize()


def infer_scenario(text: str, available: set[str]) -> str | None:
    lowered = f" {text.lower()} "
    for scenario, words in SCENARIO_WORDS.items():
        if scenario in available and any(w in lowered for w in words):
            return scenario
    return None


# CONTEXT (the facts the answer is written from)

def _requirements(db: Session, service_id: int, scenario: str | None):
    rows = db.scalars(
        select(ServiceRequirement).options(joinedload(ServiceRequirement.requirement))
        .where(ServiceRequirement.service_id == service_id)
        .order_by(ServiceRequirement.service_requirement_id)
    ).all()
    if scenario:
        return [r for r in rows if r.scenario in (scenario, "general")]
    return rows


def gather_context(db: Session, query: str, conv: Conversation, lang: str) -> dict:
    """Facts for this question: the service, its checklist, forms, documents, offices."""
    ctx: dict = {"service": None, "scenarios": [], "requirements": [], "forms": [], "documents": [],
                 "offices": [], "others": []}
    service = db.get(Service, conv.service_id, options=[joinedload(Service.department)]) if conv.service_id else None
    if service:
        ctx["service"] = service
        rows = _requirements(db, service.service_id, None)
        ctx["scenarios"] = sorted({r.scenario for r in rows if r.scenario != "general"})
        ctx["requirements"] = _requirements(db, service.service_id, conv.scenario) if (
            conv.scenario or not ctx["scenarios"]) else []
        ctx["forms"] = list(db.scalars(select(Form).where(Form.service_id == service.service_id)))
        ctx["documents"] = list(db.scalars(select(GovDocument).where(
            GovDocument.service_id == service.service_id, GovDocument.is_published.is_(True))))
    seen_docs = {d.document_id for d in ctx["documents"]}
    for hit in rag.search(db, query, k=8, kinds={"document", "office", "form"}):
        if hit.kind == "document" and hit.ref_id not in seen_docs:
            doc = db.get(GovDocument, hit.ref_id)
            if doc and doc.is_published:
                ctx["documents"].append(doc)
                seen_docs.add(doc.document_id)
        elif hit.kind == "office" and len(ctx["offices"]) < 3:
            office = db.get(Office, hit.ref_id)
            if office:
                ctx["offices"].append(office)
        elif hit.kind == "form" and service is None and len(ctx["forms"]) < 3:
            form = db.get(Form, hit.ref_id)
            if form:
                ctx["forms"].append(form)
    ctx["documents"] = ctx["documents"][:4]
    return ctx


def context_text(ctx: dict, lang: str) -> str:
    lines = []
    s = ctx["service"]
    if s:
        lines.append(f"SERVICE: {s.service_name} (department: {s.department.department_name})")
        if s.description:
            lines.append(f"About: {s.description}")
        if s.processing_days is not None:
            lines.append(f"Typical processing time: {s.processing_days} days")
        if s.official_source_url:
            lines.append(f"Official source: {s.official_source_url} (last verified: {s.last_verified_date or 'not yet verified'})")
        if ctx["scenarios"]:
            lines.append("Situations covered: " + ", ".join(scenario_label(x) for x in ctx["scenarios"]))
    if ctx["requirements"]:
        lines.append("REQUIRED DOCUMENTS:")
        for i, r in enumerate(ctx["requirements"], 1):
            q = r.requirement
            opt = "" if r.is_mandatory else " (only if it applies)"
            lines.append(f"{i}. {q.title}{opt} - {q.description or ''} Where to get it: {q.how_to_obtain or 'see official source'}")
    for f in ctx["forms"]:
        lines.append(f"FORM: {f.form_name} - {f.form_url}")
    for d in ctx["documents"]:
        snippet = (d.description or d.content_text or "")[:300]
        lines.append(f"DOCUMENT: {d.title} ({d.category or 'document'}). {snippet}")
    for o in ctx["offices"]:
        lines.append(f"OFFICE: {o.office_name}, {o.address or o.district or ''}. Hours: {o.opening_hours or 'not listed'}. Phone: {o.phone or 'not listed'}")
    return "\n".join(lines) if lines else "No matching information was found."


def build_sources(ctx: dict, lang: str) -> list[dict]:
    out, s = [], ctx["service"]
    if s and s.official_source_url:
        out.append({"kind": "official", "title": f"{s.service_name}: official page", "url": s.official_source_url})
    for f in ctx["forms"]:
        out.append({"kind": "form", "title": localized(f, "form_name", lang), "url": f.form_url})
    for d in ctx["documents"]:
        item = {"kind": "document", "title": d.title, "document_id": d.document_id, "url": d.source_url}
        if d.file_path:
            item["download_url"] = f"/api/v1/documents/{d.document_id}/download"
            item["size_bytes"] = d.size_bytes
        out.append(item)
    return out


def build_suggestions(ctx: dict, conv: Conversation, db: Session) -> list[str]:
    if ctx["service"] and ctx["scenarios"] and not conv.scenario:
        return [scenario_label(x) for x in ctx["scenarios"]]
    if ctx["service"]:
        tips = ["Where do I get these documents?", "How do I fill the form?", "Which office should I visit?"]
        return tips if (ctx["forms"] or ctx["documents"]) else tips[:1] + tips[2:]
    names = db.scalars(select(Service.service_name).order_by(Service.service_name).limit(4)).all()
    return list(names)


# THE BUILT-IN WRITER (used when Ollama is not running)

def compose_fallback(ctx: dict, conv: Conversation) -> str:
    s = ctx["service"]
    if s:
        if ctx["scenarios"] and not conv.scenario:
            options = "\n".join(f"- {scenario_label(x)}" for x in ctx["scenarios"])
            return (f"I can help with **{s.service_name}**. The documents depend on your situation. "
                    f"Which one describes you?\n{options}")
        head = f"Here is what you need for **{s.service_name}**" + (f" ({scenario_label(conv.scenario)})" if conv.scenario else "") + ":"
        lines = [head]
        for i, r in enumerate(ctx["requirements"], 1):
            q = r.requirement
            opt = "" if r.is_mandatory else " (only if it applies)"
            where = f" Where to get it: {q.how_to_obtain}" if q.how_to_obtain else ""
            lines.append(f"{i}. **{q.title}**{opt}.{where}")
        if not ctx["requirements"]:
            lines.append("I do not have the document list for this yet. Please check the official page below.")
        extra = []
        if ctx["forms"]:
            extra.append("Forms: " + ", ".join(f.form_name for f in ctx["forms"]) + ". You can open them from the links under this message.")
        if ctx["documents"]:
            extra.append("Documents I found: " + ", ".join(d.title for d in ctx["documents"]) + ".")
        if s.processing_days is not None:
            extra.append(f"Typical processing time: about {s.processing_days} days.")
        if s.official_source_url:
            verified = f"last verified {s.last_verified_date}" if s.last_verified_date else "please confirm with the official source"
            extra.append(f"Official source: {s.official_source_url} ({verified}).")
        lines += [""] + extra + ["", "When you are ready, press **Create Checklist** to save these steps and tick them off."]
        return "\n".join(lines)
    found = []
    for d in ctx["documents"]:
        found.append(f"- {d.title}: {(d.description or '')[:120]}".rstrip(": "))
    for o in ctx["offices"]:
        found.append(f"- {o.office_name}" + (f", {o.address}" if o.address else "") + (f" - {o.phone}" if o.phone else ""))
    for f in ctx["forms"]:
        found.append(f"- Form: {f.form_name}")
    if found:
        return "I found this that may help:\n" + "\n".join(found) + "\n\nTell me which service you need and I will list the documents."
    return ("I could not find that in my information yet. Try telling me the service in a few words, for example "
            "\"new passport\" or \"birth certificate copy\", or choose one of the suggestions below. "
            "You can also check the official government website for the latest details.")


# ONE MESSAGE

def _history_for_llm(conv: Conversation) -> list[dict]:
    out = []
    for m in conv.messages[-HISTORY_TURNS * 2:]:
        out.append({"role": m.role, "content": (m.meta or {}).get("en") or m.content})
    return out


def _checklist_note(db: Session, conv: Conversation) -> str:
    cl = db.scalar(select(Checklist).where(Checklist.conversation_id == conv.conversation_id))
    if not cl:
        return ""
    done = [i.text for i in cl.items if i.is_done]
    left = [i.text for i in cl.items if not i.is_done]
    return (f"\nCHECKLIST for this conversation: \"{cl.title}\" - {len(done)} done, {len(left)} left."
            f" Done: {'; '.join(done) or 'none'}. Left: {'; '.join(left) or 'none'}.")


def send_message(db: Session, user: User, conv: Conversation, content: str, language_hint: str | None = None) -> dict:
    lang = detect_language(content, language_hint)
    credits, extra_bytes, translated_in = usage.CREDIT_COST["chat"], 0, False

    english = content
    if lang != "en":
        converted = translate.translate(content, lang, "en")
        translated_in = converted is not None
        english = converted or content
        credits += usage.CREDIT_COST["translation"] if translated_in else 0

    prior_user = [(m.meta or {}).get("en") or m.content for m in conv.messages if m.role == "user"]
    query = " ".join(prior_user[-2:] + [english])

    sid = rag.best_service(db, english) or rag.best_service(db, query)
    if sid and sid != conv.service_id:
        conv.service_id, conv.scenario = sid, None
    if conv.service_id:
        scenarios = {r.scenario for r in _requirements(db, conv.service_id, None)}
        found = infer_scenario(" ".join(prior_user + [english]), scenarios)
        if found:
            conv.scenario = found

    ctx = gather_context(db, query, conv, lang)
    if feature_enabled(db, "live_fetch"):
        if gov_fetch.refresh_if_stale(db, ctx["documents"]):
            credits += usage.CREDIT_COST["live_fetch"]

    mode = "fallback"
    reply_en = ""
    if llm.is_available():
        system = SYSTEM_PROMPT + "\n\nCONTEXT:\n" + context_text(ctx, "en") + _checklist_note(db, conv)
        messages = [{"role": "system", "content": system}] + _history_for_llm(conv) + [{"role": "user", "content": english}]
        try:
            reply_en, mode = llm.chat(messages), "ollama"
        except llm.LLMUnavailable:
            reply_en = ""
    if not reply_en:
        reply_en = compose_fallback(ctx, conv)

    reply = reply_en
    if lang != "en":
        converted = translate.translate(reply_en, "en", lang)
        if converted:
            reply = converted
            credits += usage.CREDIT_COST["translation"]

    now = utcnow()
    user_msg = ChatMessage(conversation_id=conv.conversation_id, role="user", content=content,
                           meta={"language": lang, "en": english}, sources=[], suggestions=[], created_at=now)
    bot_msg = ChatMessage(conversation_id=conv.conversation_id, role="assistant", content=reply,
                          sources=build_sources(ctx, lang), suggestions=build_suggestions(ctx, conv, db),
                          meta={"language": lang, "en": reply_en, "ai_mode": mode}, created_at=utcnow())
    db.add_all([user_msg, bot_msg])
    if conv.title == "New chat":
        conv.title = (ctx["service"].service_name if ctx["service"] else re.sub(r"\s+", " ", content).strip()[:60]) or "New chat"
    conv.language, conv.updated_at = lang, utcnow()
    usage.record(db, user, "chat", credits, len(content.encode()) + len(reply.encode()) + extra_bytes, detail=mode)
    db.flush()
    return {"user_message": user_msg, "assistant_message": bot_msg}
