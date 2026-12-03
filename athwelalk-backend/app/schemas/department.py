"""Response shape for departments."""
from pydantic import BaseModel


class DepartmentOut(BaseModel):
    department_id: int
    department_name: str
    website: str | None
    phone: str | None
    email: str | None
