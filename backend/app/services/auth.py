"""Account registration and authentication rules."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import EmailAlreadyRegistered, InvalidCredentials
from app.models import ROLE_USER, User
from app.security import dummy_password_hash, hash_password, verify_password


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


def authenticate_user(session: Session, email: str, password: str) -> User:
    """Return the user for valid credentials.

    An unknown email and a wrong password raise the same error after the same
    amount of hashing work, so neither the response nor its timing reveals
    which emails are registered.
    """
    user = session.scalars(select(User).where(User.email == email)).one_or_none()
    password_hash = user.password_hash if user else dummy_password_hash()
    if not verify_password(password_hash, password) or user is None:
        raise InvalidCredentials("Invalid email or password")
    return user
