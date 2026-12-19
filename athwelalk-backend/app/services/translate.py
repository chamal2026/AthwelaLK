"""Translation for Sinhala and Tamil.

Llama 3.2 is not reliable in Sinhala or Tamil, so the chat works in English inside and
translates at the edges: the question goes to English, the answer comes back in the user's
language. Providers (TRANSLATION_PROVIDER in .env):

    libretranslate  a free translation server you run yourself (LIBRETRANSLATE_URL)
    ollama          asks the same Llama model to translate (works, lower quality)
    auto            libretranslate if its URL is set, otherwise ollama
    none            no translation (answers stay in English)

translate() returns None when it could not translate, and the caller keeps the English text.
"""
import httpx2

from app.core.app_settings import app_settings
from app.services import llm
from app.services.lang_detect import LANGUAGE_NAMES

MAX_PART = 1200


def _parts(text: str) -> list[str]:
    """Split long text on blank lines so each request stays small."""
    parts, current = [], ""
    for block in text.split("\n\n"):
        if current and len(current) + len(block) > MAX_PART:
            parts.append(current)
            current = block
        else:
            current = f"{current}\n\n{block}" if current else block
    if current:
        parts.append(current)
    return parts


def _libre(text: str, source: str, target: str) -> str:
    r = httpx2.post(
        f"{app_settings.LIBRETRANSLATE_URL.rstrip('/')}/translate",
        json={"q": text, "source": source, "target": target, "format": "text",
              "api_key": app_settings.LIBRETRANSLATE_API_KEY},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["translatedText"]


def _ollama(text: str, source: str, target: str) -> str:
    prompt = (f"Translate the text from {LANGUAGE_NAMES[source]} to {LANGUAGE_NAMES[target]}. "
              "Keep numbers, links and line breaks. Reply with the translation only.")
    return llm.chat([{"role": "system", "content": prompt}, {"role": "user", "content": text}],
                    temperature=0.1)


def provider() -> str:
    choice = app_settings.TRANSLATION_PROVIDER.lower()
    if choice == "auto":
        return "libretranslate" if app_settings.LIBRETRANSLATE_URL else "ollama"
    return choice


def translate(text: str, source: str, target: str) -> str | None:
    if source == target or not text.strip():
        return text
    name = provider()
    try:
        if name == "libretranslate":
            return "\n\n".join(_libre(p, source, target) for p in _parts(text))
        if name == "ollama" and llm.is_available():
            return "\n\n".join(_ollama(p, source, target) for p in _parts(text))
    except (httpx2.HTTPError, KeyError, ValueError, llm.LLMUnavailable):
        return None
    return None
