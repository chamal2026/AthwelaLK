"""Pick the language a message is written in, from its letters."""
import re

SINHALA = re.compile(r"[඀-෿]")
TAMIL = re.compile(r"[஀-௿]")
LANGUAGE_NAMES = {"en": "English", "si": "Sinhala", "ta": "Tamil"}


def detect_language(text: str, hint: str | None = None) -> str:
    """'si' or 'ta' when the text has enough Sinhala or Tamil letters, otherwise 'en'."""
    sinhala, tamil = len(SINHALA.findall(text)), len(TAMIL.findall(text))
    if sinhala == 0 and tamil == 0:
        return "en"
    return "si" if sinhala >= tamil else "ta"
