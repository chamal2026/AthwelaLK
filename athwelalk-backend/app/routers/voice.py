"""Voice input.

Normal path: the browser turns speech into text itself (Web Speech API, free) and sends the text to
the chat like any typed message, together with the language it heard (language_hint).

Backup path for browsers without speech recognition: the app records a short audio clip and posts it
here. The server transcribes it with faster-whisper if that package is installed (optional,
free and offline: see requirements-voice.txt). Otherwise this answers 501 and the microphone
button is simply hidden.
"""
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.deps import CurrentUser, feature_required
from app.core.errors import ApiError, bad_request, not_implemented
from app.schemas.common import NOT_IMPLEMENTED
from app.services.lang_detect import detect_language

router = APIRouter(prefix="/voice", tags=["Voice"], responses=NOT_IMPLEMENTED,
                   dependencies=[Depends(feature_required("voice_input"))])
MAX_AUDIO = 10 * 1024 * 1024
_model = None


def server_transcription_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


@router.get("/capabilities")
def capabilities():
    return {"server_transcription": server_transcription_available()}


@router.post("/transcribe")
async def transcribe(user: CurrentUser, audio: UploadFile = File(...)):
    global _model
    if not server_transcription_available():
        raise not_implemented("Server voice transcription")
    data = await audio.read()
    if not data or len(data) > MAX_AUDIO:
        raise bad_request("bad_audio", "The audio clip is empty or larger than 10 MB.")
    from faster_whisper import WhisperModel
    if _model is None:
        _model = WhisperModel("small", device="cpu", compute_type="int8")
    with tempfile.NamedTemporaryFile(suffix=Path(audio.filename or "clip.webm").suffix or ".webm") as tmp:
        tmp.write(data)
        tmp.flush()
        segments, info = _model.transcribe(tmp.name, vad_filter=True)
        text = " ".join(s.text.strip() for s in segments).strip()
    if not text:
        raise ApiError(422, "nothing_heard", "I could not hear anything. Please try again.")
    return {"text": text, "language": info.language if info.language in ("en", "si", "ta") else detect_language(text)}
