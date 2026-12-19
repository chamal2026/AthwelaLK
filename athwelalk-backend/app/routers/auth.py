"""Sign-up, sign-in and the signed-in user's own profile and usage."""
import time

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, feature_required
from app.core.errors import ApiError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.ext_models import UserProfile
from app.models.pg_models import User
from app.schemas.auth import (
    LoginRequest, PasswordChange, ProfileUpdate, RegisterRequest, TokenResponse, UsageOut, UserOut,
)
from app.schemas.common import UNAUTHORIZED, Message
from app.services import usage

router = APIRouter(tags=["Account"])

# A very small brake on password guessing: 5 wrong tries per email in 10 minutes.
_failures: dict[str, list[float]] = {}
MAX_TRIES, WINDOW = 5, 600


def _too_many(email: str) -> bool:
    now = time.monotonic()
    tries = [t for t in _failures.get(email, []) if now - t < WINDOW]
    _failures[email] = tries
    return len(tries) >= MAX_TRIES


def user_out(db, user: User) -> UserOut:
    profile = usage.get_profile(db, user)
    return UserOut(user_id=user.user_id, full_name=user.full_name, email=user.email, role=user.role,
                   language=user.language, plan=profile.plan.name if profile.plan else None,
                   created_at=user.created_at)


@router.post("/auth/register", response_model=TokenResponse, status_code=201,
             dependencies=[Depends(feature_required("registration"))])
def register(body: RegisterRequest, db: DbSession):
    email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise ApiError(409, "email_taken", "An account with this email already exists.")
    user = User(full_name=body.full_name.strip(), email=email, password_hash=hash_password(body.password),
                role="citizen", language=body.language)
    db.add(user)
    db.flush()
    usage.get_profile(db, user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.user_id, user.role), user=user_out(db, user))


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession):
    email = body.email.strip().lower()
    if _too_many(email):
        raise ApiError(429, "too_many_attempts", "Too many wrong tries. Please wait a few minutes and try again.")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        _failures.setdefault(email, []).append(time.monotonic())
        raise ApiError(401, "invalid_credentials", "The email or password is not correct.")
    profile = usage.get_profile(db, user)
    if profile.is_blocked:
        raise ApiError(403, "account_blocked", "This account has been blocked. Please contact support.")
    _failures.pop(email, None)
    db.commit()
    return TokenResponse(access_token=create_access_token(user.user_id, user.role), user=user_out(db, user))


@router.get("/auth/me", response_model=UserOut, responses=UNAUTHORIZED)
def me(user: CurrentUser, db: DbSession):
    out = user_out(db, user)
    db.commit()
    return out


@router.patch("/auth/me", response_model=UserOut, responses=UNAUTHORIZED)
def update_me(body: ProfileUpdate, user: CurrentUser, db: DbSession):
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.language is not None:
        user.language = body.language
    db.commit()
    return user_out(db, user)


@router.post("/auth/change-password", response_model=Message, responses=UNAUTHORIZED)
def change_password(body: PasswordChange, user: CurrentUser, db: DbSession):
    if not verify_password(body.current_password, user.password_hash):
        raise ApiError(400, "wrong_password", "The current password is not correct.")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return Message(message="Password changed.")


@router.get("/me/usage", response_model=UsageOut, responses=UNAUTHORIZED)
def my_usage(user: CurrentUser, db: DbSession):
    summary = usage.usage_summary(db, user)
    db.commit()
    return summary
