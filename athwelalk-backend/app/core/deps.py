"""Shared dependencies: who is signed in, admin-only routes and locked features."""
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import decode_access_token
from app.db import db_connection
from app.models.ext_models import FeatureFlag, UserProfile
from app.models.pg_models import User

bearer = HTTPBearer(auto_error=False)      # we send our own error format instead of FastAPI's


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(db_connection),
) -> User | None:
    if creds is None:
        return None
    payload = decode_access_token(creds.credentials)
    if not payload:
        return None
    user = db.get(User, int(payload["sub"]))
    if user is not None:
        profile = db.get(UserProfile, user.user_id)
        if profile is not None and profile.is_blocked:
            raise ApiError(403, "account_blocked", "This account has been blocked. Please contact support.")
    return user


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise ApiError(401, "unauthorized", "Please sign in to continue.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Only administrators can do this.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
AdminUser = Annotated[User, Depends(require_admin)]
DbSession = Annotated[Session, Depends(db_connection)]


def feature_enabled(db: Session, key: str) -> bool:
    flag = db.get(FeatureFlag, key)
    return True if flag is None else bool(flag.is_enabled)


def feature_required(key: str):
    """Use as a route dependency:  dependencies=[Depends(feature_required("chat"))]"""

    def check(db: Session = Depends(db_connection)) -> None:
        flag = db.get(FeatureFlag, key)
        if flag is not None and not flag.is_enabled:
            raise ApiError(403, "feature_locked", f"{flag.label} is not available right now.")

    return check
