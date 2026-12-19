"""All times are stored as UTC without a timezone. The API sends them with a trailing Z."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
