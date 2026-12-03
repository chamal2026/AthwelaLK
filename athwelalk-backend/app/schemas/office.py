"""Response shape for government offices."""
from pydantic import BaseModel


class OfficeOut(BaseModel):
    office_id: int
    department_id: int
    office_name: str
    address: str | None
    district: str | None
    latitude: float | None
    longitude: float | None
    maps_url: str | None          # Google Maps link, or null when the office has no coordinates
    opening_hours: str | None
    phone: str | None
