# Project notes (for the team and the assessors - NOT shown on the website)

## 1. Where the AI gets government information

The chat answers only from information we hold, in this order:

1. **Database** - services, requirements ("documents to bring"), forms, offices (`pg_models.py`).
2. **Local document store** - files and web pages kept in `storage/documents` with their text in `gov_documents`.
   Administrators add regional or village-office documents by upload (Admin > Documents and sources).
3. **Live fetch** - when a stored document has a refresh interval, the system downloads the official page again
   and updates the stored copy (`gov_fetch.refresh_if_stale`). This costs +2 credits.

### Source restriction (project document only)

The system may download only from the websites listed in `source_domains` (Admin > Documents and sources).
Default list, **to be confirmed by the team because the brief did not name them clearly**:

| Name | Domain |
|---|---|
| Department of Motor Traffic (DMT) | dmt.gov.lk (start page https://dmt.gov.lk/) |
| Inland Revenue Department (IRD) | ird.gov.lk (start page https://www.ird.gov.lk/SitePages/Default.aspx) |
| Government Information Centre (GIC) | gic.gov.lk (start page https://gic.gov.lk/) |
| Department of Immigration and Emigration | immigration.gov.lk (start page https://www.immigration.gov.lk/) |

For now the system retrieves data only from these four websites. The earlier defaults (gov.lk, drp.gov.lk, rgd.gov.lk)
are removed automatically at start-up. An administrator can press **Sync** (Admin > Documents) to read a source's
start page and download the documents it links to. This restriction is stated only in project documents, never on the public site.

A domain also covers its sub-domains (`www.rgd.gov.lk`). Downloads are refused for any other site, for IP
addresses and `localhost`, and when a redirect leaves the list. The restriction is deliberately **not** mentioned
anywhere on the public website.

### Retrieval limits (project document only)

* Search is a simple keyword ranking (BM25) written in plain Python (`services/rag.py`). It understands words, not
  meaning: a question phrased very differently from our data may find nothing. The chat then says it could not find
  the answer instead of guessing.
* Only the first 50 PDF pages and 60,000 characters of a document are indexed.
* Scanned PDFs (pictures of text) have no extractable text; they can still be offered for download.
* Answers are as good as the stored data. Sample data is **unverified**: check it against the official site and set
  "last verified" in the admin page.
* The index is rebuilt in memory after every admin change. It can be swapped for a vector database later without
  changing the API.

## 2. Language

The chat thinks in English. The language of the user's message is detected from its script (Sinhala, Tamil, English).
If it is Sinhala or Tamil, the question is translated to English, answered, and the answer is translated back so the
user gets one language only. Translation uses (in order, setting `TRANSLATION_PROVIDER`): a LibreTranslate server,
the local Llama model, or nothing (then the answer stays in English). Llama 3.2 is weak in Sinhala and Tamil, so a
LibreTranslate server (free, self-hosted) gives better results.

## 3. Credits, plans and limits

Each user has a plan (Free / Standard / Pro by default). Limits: credits per month, messages per day, data MB per
month. Costs: chat message 1, live fetch +2, translation +1. Administrators can override the limits per user,
block users, lock features and edit plans. Admin accounts are never limited but their use is recorded.

## 4. What was not tested in the build environment

* Ollama / Llama 3.2 (not installed there): the chat's built-in fallback writer was tested; the Ollama call is
  tested with a fake server only.
* LibreTranslate and live government websites (network blocked): tested with fake responses only.
* Browser voice recognition (needs a real microphone and Chrome/Edge).
* Sinhala/Tamil voice quality depends on the browser.

## 5. Security notes

Passwords are hashed (bcrypt). Tokens expire after 8 hours. Change `SECRET_KEY`, `ADMIN_PASSWORD` in `.env` before
any real use. The sign-in and Q&A forms have simple rate limits. Chat text is shown as plain text (no HTML).
