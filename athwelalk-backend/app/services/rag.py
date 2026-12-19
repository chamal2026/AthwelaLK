"""Simple search over the knowledge base (the retrieval part of RAG).

What is searched: services, their requirements, forms, offices and the text of stored documents.
How: a small BM25 keyword score in plain Python. The knowledge base is small (hundreds of
rows), so this is fast and needs no extra server. Later it can be swapped for a vector
database without changing the callers: they only use search() and best_service().

The index is built once and reused until something changes (call invalidate()).
"""
import math
import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.ext_models import GovDocument
from app.models.pg_models import Form, Office, Service, ServiceRequirement

STOP = set("""a an and are as at be but by can do does for from get have how i if in into is it its me my
need of on or our so that the their them then there these they this to us want was we what when where which
who will with would you your please about apply applying application new help tell should could""".split())
SPLIT = re.compile(r"[\s.,;:!?()\[\]{}\"'“”‘’/\\\-–—]+")
MIN_SCORE = 1.5          # below this a result is probably not about the question


def tokens(text: str) -> list[str]:
    out = []
    for word in SPLIT.split((text or "").lower()):
        if not word or word in STOP:
            continue
        if word.isascii() and len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        out.append(word)
    return out


@dataclass
class Hit:
    kind: str                 # service | requirement | form | office | document
    ref_id: int
    title: str
    text: str
    url: str | None
    service_id: int | None
    score: float = 0.0
    extra: dict = field(default_factory=dict)


class Index:
    def __init__(self, hits: list[Hit]):
        self.hits = hits
        self.tf = []
        self.df: dict[str, int] = {}
        self.lengths = []
        for h in hits:
            words = tokens(h.title) * 3 + tokens(h.text)       # the title counts three times
            counts: dict[str, int] = {}
            for w in words:
                counts[w] = counts.get(w, 0) + 1
            self.tf.append(counts)
            self.lengths.append(len(words) or 1)
            for w in counts:
                self.df[w] = self.df.get(w, 0) + 1
        self.avg = (sum(self.lengths) / len(self.lengths)) if self.lengths else 1

    def search(self, query: str, k: int = 6, kinds: set[str] | None = None) -> list[Hit]:
        q = tokens(query)
        n = len(self.hits)
        scored = []
        for i, h in enumerate(self.hits):
            if kinds and h.kind not in kinds:
                continue
            score = 0.0
            for w in set(q):
                f = self.tf[i].get(w)
                if not f:
                    continue
                idf = math.log(1 + (n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                score += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * self.lengths[i] / self.avg))
            if score > 0:
                scored.append((score, i))
        scored.sort(reverse=True)
        out = []
        for score, i in scored[:k]:
            h = self.hits[i]
            out.append(Hit(h.kind, h.ref_id, h.title, h.text, h.url, h.service_id, round(score, 3), h.extra))
        return out


# A version number lets every worker know when to rebuild the index.
_cache: dict = {"version": 0, "built": -1, "index": None}


def invalidate() -> None:
    _cache["version"] += 1


def _chunks(text: str, size: int = 700) -> list[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    return [text[i:i + size] for i in range(0, min(len(text), 7000), size)] or []


def build_index(db: Session) -> Index:
    hits: list[Hit] = []
    services = db.scalars(select(Service).options(joinedload(Service.department))).all()
    for s in services:
        names = " ".join(filter(None, [s.service_name_si, s.service_name_ta]))
        text = " ".join(filter(None, [s.description, s.department.department_name, names]))
        hits.append(Hit("service", s.service_id, s.service_name, text, s.official_source_url, s.service_id))

    rows = db.scalars(select(ServiceRequirement).options(joinedload(ServiceRequirement.requirement))).all()
    for r in rows:
        q = r.requirement
        text = " ".join(filter(None, [q.description, q.how_to_obtain, r.scenario.replace("_", " ")]))
        hits.append(Hit("requirement", r.service_requirement_id, q.title, text, q.official_source_url,
                        r.service_id, extra={"scenario": r.scenario}))

    for f in db.scalars(select(Form)).all():
        hits.append(Hit("form", f.form_id, f.form_name, "form application download", f.form_url, f.service_id))

    for o in db.scalars(select(Office)).all():
        text = " ".join(filter(None, [o.address, o.district, o.opening_hours, "office location contact"]))
        hits.append(Hit("office", o.office_id, o.office_name, text, None, None))

    for d in db.scalars(select(GovDocument).where(GovDocument.is_published.is_(True))).all():
        base = {"mime": d.mime_type, "has_file": bool(d.file_path)}
        intro = " ".join(filter(None, [d.description, d.category]))
        hits.append(Hit("document", d.document_id, d.title, intro, d.source_url, d.service_id, extra=base))
        for chunk in _chunks(d.content_text or ""):
            hits.append(Hit("document", d.document_id, d.title, chunk, d.source_url, d.service_id, extra=base))
    return Index(hits)


def get_index(db: Session) -> Index:
    if _cache["index"] is None or _cache["built"] != _cache["version"]:
        _cache["index"] = build_index(db)
        _cache["built"] = _cache["version"]
    return _cache["index"]


def search(db: Session, query: str, k: int = 6, kinds: set[str] | None = None) -> list[Hit]:
    return [h for h in get_index(db).search(query, k=k, kinds=kinds) if h.score >= MIN_SCORE]


def best_service(db: Session, query: str) -> int | None:
    """The service a question is most likely about, or None when nothing fits well."""
    votes: dict[int, float] = {}
    for h in get_index(db).search(query, k=8):
        if h.service_id and h.score >= MIN_SCORE:
            votes[h.service_id] = votes.get(h.service_id, 0) + h.score
    if not votes:
        return None
    ranked = sorted(votes.items(), key=lambda kv: kv[1], reverse=True)
    if len(ranked) > 1 and ranked[0][1] < ranked[1][1] * 1.15:
        return None                    # too close to call: ask a clarifying question instead
    return ranked[0][0]
