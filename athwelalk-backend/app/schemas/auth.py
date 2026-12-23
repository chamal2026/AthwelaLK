"""Sign-up, sign-in, profile and usage shapes."""
from pydantic import BaseModel, Field

from app.i18n import Lang
from app.schemas.common import UtcDatetime

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(max_length=250, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=72)
    language: Lang = "en"


class LoginRequest(BaseModel):
    email: str = Field(max_length=250, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=72)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=150)
    language: Lang | None = None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str
    language: str
    plan: str | None = None
    created_at: UtcDatetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UsageOut(BaseModel):
    plan: str
    price_label: str
    unlimited: bool
    credits_used: int
    credits_limit: int
    credits_left: int | None
    data_used_bytes: int
    data_limit_bytes: int
    messages_today: int
    daily_limit: int
    period_start: UtcDatetime
