"""PLANNED: sign-up, sign-in and the current user. Every route answers 501 until it is built."""
from fastapi import APIRouter

from app.core.errors import not_implemented
from app.schemas.common import NOT_IMPLEMENTED
from app.schemas.planned import LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["Auth (planned)"], responses=NOT_IMPLEMENTED)


@router.post("/register")
def register(body: RegisterRequest):
    raise not_implemented("Registration")


@router.post("/login")
def login(body: LoginRequest):
    raise not_implemented("Sign-in")


@router.get("/me")
def me():
    raise not_implemented("The current user")
