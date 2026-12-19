"""Download documents and pages from the official government websites.

Only the websites listed (and enabled) in the source_domains table can be reached. Redirects are
followed by hand and checked again, local addresses are refused, and size and time are capped.
Downloaded files are kept in the storage folder, their text goes into the database for search.
"""
import hashlib
import ipaddress
import re
import uuid
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlparse

import httpx2
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.app_settings import app_settings
from app.core.timeutil import utcnow
from app.models.ext_models import GovDocument, SourceDomain
from app.services import rag

FILE_EXTENSIONS = (".pdf", ".doc", ".docx", ".xls", ".xlsx")
MAX_REDIRECTS = 4
_transport = None          # tests set this to a fake network; real runs leave it None


class FetchError(Exception):
    """A readable reason why a download did not work."""


def set_transport(transport) -> None:
    global _transport
    _transport = transport


# CHECKING THE ADDRESS

def allowed_domains(db: Session) -> list[str]:
    return [d.lower() for d in db.scalars(select(SourceDomain.domain).where(SourceDomain.is_enabled.is_(True)))]


def check_url(db: Session, url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not host:
        raise FetchError("Enter a full web address that starts with http:// or https://")
    if host == "localhost" or _is_ip(host):
        raise FetchError("This address is not allowed.")
    if not any(host == d or host.endswith("." + d) for d in allowed_domains(db)):
        raise FetchError("This website is not on the list of allowed official sources.")
    return parsed.geturl()


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


# DOWNLOADING

def fetch(db: Session, url: str) -> tuple[bytes, str, str]:
    """Returns (content, mime_type, final_url). Raises FetchError with a plain reason."""
    max_bytes = app_settings.MAX_UPLOAD_MB * 1024 * 1024
    current = check_url(db, url)
    try:
        with httpx2.Client(timeout=app_settings.FETCH_TIMEOUT, follow_redirects=False,
                           transport=_transport, headers={"User-Agent": "AthwelaLK/1.0 (citizen information helper)"}) as client:
            for _ in range(MAX_REDIRECTS + 1):
                response = client.get(current)
                if response.is_redirect and response.headers.get("location"):
                    current = check_url(db, urljoin(current, response.headers["location"]))
                    continue
                break
            else:
                raise FetchError("Too many redirects.")
    except httpx2.HTTPError as exc:
        raise FetchError("The website could not be reached right now.") from exc
    if response.status_code >= 400:
        raise FetchError(f"The website answered with an error ({response.status_code}).")
    if len(response.content) > max_bytes:
        raise FetchError(f"The file is larger than {app_settings.MAX_UPLOAD_MB} MB.")
    mime = response.headers.get("content-type", "application/octet-stream").split(";")[0].strip().lower()
    return response.content, mime, current


# READING TEXT

class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip, self.links, self._href, self._text = [], 0, [], None, []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self._href is not None:
                self._text.append(data)


def extract_text(data: bytes, mime: str) -> str:
    """Plain text from a PDF or web page. Other types return an empty string."""
    try:
        if mime == "application/pdf" or data[:5] == b"%PDF-":
            reader = PdfReader(BytesIO(data))
            pages = [(page.extract_text() or "") for page in reader.pages[:50]]
            return re.sub(r"\s+", " ", " ".join(pages)).strip()[:60000]
        if mime in ("text/html", "application/xhtml+xml"):
            parser = _TextExtractor()
            parser.feed(data.decode("utf-8", errors="ignore"))
            return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()[:60000]
        if mime.startswith("text/"):
            return re.sub(r"\s+", " ", data.decode("utf-8", errors="ignore")).strip()[:60000]
    except Exception:  # noqa: BLE001  a broken file should not stop the import
        return ""
    return ""


def discover_links(data: bytes, base_url: str) -> list[dict]:
    """Downloadable files (PDF, Word, Excel) linked from a web page."""
    parser = _TextExtractor()
    parser.feed(data.decode("utf-8", errors="ignore"))
    seen, found = set(), []
    for href, text in parser.links:
        full = urljoin(base_url, href)
        if urlparse(full).path.lower().endswith(FILE_EXTENSIONS) and full not in seen:
            seen.add(full)
            name = urlparse(full).path.rsplit("/", 1)[-1]
            found.append({"title": text or name, "url": full, "file_name": name})
    return found


# STORING

def safe_name(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "document"
    return name[-120:]


def save_file(data: bytes, file_name: str) -> str:
    """Write the file into the storage folder; returns its path relative to that folder."""
    folder = app_settings.storage_path / "documents"
    folder.mkdir(parents=True, exist_ok=True)
    relative = f"documents/{uuid.uuid4().hex[:12]}_{safe_name(file_name)}"
    (app_settings.storage_path / relative).write_bytes(data)
    return relative


def file_path(doc: GovDocument):
    if not doc.file_path:
        return None
    path = (app_settings.storage_path / doc.file_path).resolve()
    return path if str(path).startswith(str(app_settings.storage_path.resolve())) and path.exists() else None


def store_document(db: Session, *, data: bytes, mime: str, file_name: str, title: str, source_url: str | None,
                   source_name: str | None = None, description: str | None = None, category: str | None = None,
                   service_id: int | None = None, refresh_hours: int | None = None) -> GovDocument:
    is_page = mime in ("text/html", "application/xhtml+xml")
    doc = GovDocument(
        title=title[:200], description=description, category=category, source_name=source_name,
        source_url=source_url, mime_type=mime, size_bytes=len(data),
        content_text=extract_text(data, mime), content_hash=hashlib.sha256(data).hexdigest(),
        service_id=service_id, is_published=True, fetched_at=utcnow(), refresh_hours=refresh_hours,
    )
    if not is_page:
        doc.file_name = safe_name(file_name)
        doc.file_path = save_file(data, file_name)
    db.add(doc)
    db.flush()
    rag.invalidate()
    return doc


def import_url(db: Session, url: str, *, title: str | None = None, **kwargs) -> GovDocument:
    data, mime, final_url = fetch(db, url)
    file_name = urlparse(final_url).path.rsplit("/", 1)[-1] or "page.html"
    source = urlparse(final_url).hostname
    return store_document(db, data=data, mime=mime, file_name=file_name, title=title or file_name,
                          source_url=final_url, source_name=kwargs.pop("source_name", source), **kwargs)


def refresh_document(db: Session, doc: GovDocument) -> bool:
    """Download the source again. True when the content changed."""
    if not doc.source_url:
        raise FetchError("This document has no source address to refresh from.")
    data, mime, _ = fetch(db, doc.source_url)
    doc.fetched_at = utcnow()
    new_hash = hashlib.sha256(data).hexdigest()
    if new_hash == doc.content_hash:
        return False
    doc.content_hash, doc.size_bytes, doc.content_text = new_hash, len(data), extract_text(data, mime)
    if doc.file_path:
        old = file_path(doc)
        doc.file_path = save_file(data, doc.file_name or "document")
        if old:
            old.unlink(missing_ok=True)
    rag.invalidate()
    return True


def refresh_if_stale(db: Session, docs: list[GovDocument]) -> int:
    """Best effort: refresh documents whose refresh_hours has passed. Never raises."""
    refreshed = 0
    for doc in docs:
        if not doc.refresh_hours or not doc.source_url:
            continue
        if doc.fetched_at and (utcnow() - doc.fetched_at).total_seconds() < doc.refresh_hours * 3600:
            continue
        try:
            refresh_document(db, doc)
            refreshed += 1
        except FetchError:
            doc.fetched_at = utcnow()       # do not retry on every message
    return refreshed


# SYNCING A WHOLE SOURCE

MAX_SYNC_FILES = 15


def sync_source(db: Session, source: SourceDomain, *, max_files: int = MAX_SYNC_FILES) -> dict:
    """Read a source's start page, keep a searchable copy of it, and download the documents it links to.

    Documents we already have (same address) are skipped, so pressing Sync again is safe.
    Returns {"page": bool, "added": n, "skipped": n, "errors": [text]}.
    """
    url = source.start_url or f"https://{source.domain}/"
    result = {"page": False, "added": 0, "skipped": 0, "errors": []}
    data, mime, final = fetch(db, url)                       # a FetchError here stops the sync
    page = db.scalar(select(GovDocument).where(GovDocument.source_url == final))
    if page is None:
        store_document(db, data=data, mime=mime, file_name="page.html", title=f"{source.name} - official website",
                       source_url=final, source_name=source.name, category="website", refresh_hours=24)
        result["page"] = True
    else:
        refresh_document(db, page)
    for link in discover_links(data, final)[:max_files * 3]:
        if result["added"] >= max_files:
            break
        if db.scalar(select(GovDocument.document_id).where(GovDocument.source_url == link["url"])):
            result["skipped"] += 1
            continue
        try:
            import_url(db, link["url"], title=link["title"][:200], source_name=source.name, category="form")
            result["added"] += 1
        except FetchError as exc:
            result["errors"].append(f"{link['file_name']}: {exc}")
    source.last_synced_at = utcnow()
    source.last_sync_note = (f"{result['added']} added, {result['skipped']} already stored, "
                             f"{len(result['errors'])} failed")[:300]
    return result
