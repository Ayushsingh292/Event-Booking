"""Authentication endpoints: register and log in."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.security import create_access_token
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    """Log the user in: a fresh access token plus their public profile."""
    return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, session: Session = Depends(get_session)) -> TokenResponse:
    """Create a regular user account and log it in straight away."""
    user = auth_service.register_user(session, payload.email, payload.password)
    return _token_response(user)


@router.post("/login")
def login(payload: LoginRequest, session: Session = Depends(get_session)) -> TokenResponse:
    """Exchange an email and password for an access token."""
    user = auth_service.authenticate_user(session, payload.email, payload.password)
    return _token_response(user)
