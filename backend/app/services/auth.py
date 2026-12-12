"""Account registration and authentication rules."""

from sqlalchemy.orm import Session

from app.models import ROLE_USER, User
from app.security import hash_password


def register_user(session: Session, email: str, password: str) -> User:
    """Create a regular user. Admins are only ever created by the seed command."""
    user = User(email=email, password_hash=hash_password(password), role=ROLE_USER)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
