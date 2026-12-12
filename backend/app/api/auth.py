"""Authentication endpoints: register and log in."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.schemas import RegisterRequest, TokenResponse, UserOut
from app.security import create_access_token
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, session: Session = Depends(get_session)) -> TokenResponse:
    """Create a regular user account and log it in straight away."""
    user = auth_service.register_user(session, payload.email, payload.password)
    return TokenResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user))
