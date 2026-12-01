"""Language helper: pick the Sinhala/Tamil column, fall back to English."""
from typing import Literal

Lang = Literal["en", "si", "ta"]


def localized(obj, field: str, lang: str):
    """Return obj.<field>_<lang>, or the English obj.<field> if that translation is empty."""
    if lang != "en":
        value = getattr(obj, f"{field}_{lang}", None)
        if value:
            return value
    return getattr(obj, field)
