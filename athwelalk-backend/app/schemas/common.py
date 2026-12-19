"""Response shapes shared by every endpoint (see docs/API_CONVENTIONS.md)."""
from datetime import datetime
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, PlainSerializer

T = TypeVar("T")

# Times are stored as UTC. They are sent as ISO text ending in Z so the browser shows local time.
UtcDatetime = Annotated[datetime, PlainSerializer(lambda d: d.replace(tzinfo=None).isoformat(timespec="seconds") + "Z", return_type=str)]

class ListResponse(BaseModel, Generic[T]):
    """Every list endpoint answers with this, never with a bare list."""
    items: list[T]
    total: int          # how many rows match in all, not just on this page

class Message(BaseModel):
    message: str

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict] | None = None

class ErrorResponse(BaseModel):
    error: ErrorDetail

# Use in a route decorator so /docs shows the error shape:  responses=NOT_FOUND
NOT_FOUND = {404: {"model": ErrorResponse, "description": "The item does not exist"}}
NOT_IMPLEMENTED = {501: {"model": ErrorResponse, "description": "Planned, not built yet"}}
FORBIDDEN = {403: {"model": ErrorResponse, "description": "Not allowed or feature locked"}}
UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Not signed in"}}
