"""Talks to Ollama (Llama 3.2). Everything else in the app goes through chat() here."""
import time

import httpx2

from app.core.app_settings import app_settings


class LLMUnavailable(Exception):
    """Ollama is not running, too slow, or answered with an error."""


_status = {"ok": False, "checked": 0.0}


def is_available(force: bool = False) -> bool:
    """True when Ollama answers. The result is remembered for 15 seconds."""
    if not force and time.monotonic() - _status["checked"] < 15:
        return _status["ok"]
    try:
        r = httpx2.get(f"{app_settings.OLLAMA_URL}/api/tags", timeout=2)
        _status["ok"] = r.status_code == 200
    except httpx2.HTTPError:
        _status["ok"] = False
    _status["checked"] = time.monotonic()
    return _status["ok"]


def chat(messages: list[dict], *, json_format: bool = False, temperature: float = 0.2,
         timeout: int | None = None) -> str:
    """Send chat messages [{"role": "system|user|assistant", "content": "..."}] and return the reply."""
    body: dict = {
        "model": app_settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_format:
        body["format"] = "json"
    try:
        r = httpx2.post(f"{app_settings.OLLAMA_URL}/api/chat", json=body,
                        timeout=timeout or app_settings.OLLAMA_TIMEOUT)
        r.raise_for_status()
        content = r.json()["message"]["content"]
    except (httpx2.HTTPError, KeyError, ValueError) as exc:
        _status["ok"], _status["checked"] = False, time.monotonic()
        raise LLMUnavailable(str(exc)) from exc
    _status["ok"], _status["checked"] = True, time.monotonic()
    return content.strip()
