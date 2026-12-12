"""Account registration and authentication rules."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import EmailAlreadyRegistered
from app.models import ROLE_USER, User
from app.security import hash_password


def register_user(session: Session, email: str, password: str) -> User:
    """Create a regular user. Admins are only ever created by the seed command.

    Uniqueness is enforced by the database constraint rather than a prior
    lookup, so two simultaneous registrations of one email cannot both succeed.
    """
    user = User(email=email, password_hash=hash_password(password), role=ROLE_USER)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise EmailAlreadyRegistered("An account with this email already exists") from None
    session.refresh(user)
    return user
