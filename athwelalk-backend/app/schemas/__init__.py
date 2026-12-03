"""Response shapes shared by every endpoint (see docs/API_CONVENTIONS.md)."""
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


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
