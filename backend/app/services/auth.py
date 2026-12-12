"""Account registration and authentication rules."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import violates_constraint
from app.errors import EmailAlreadyRegistered, InvalidCredentials
from app.models import ROLE_ADMIN, ROLE_USER, User
from app.schemas import RegisterRequest
from app.security import dummy_password_hash, hash_password, verify_password

EMAIL_CONSTRAINT = "uq_users_email"


def register_user(session: Session, email: str, password: str) -> User:
    """Create a regular user. Admins are only ever created by the seed command.

    Uniqueness is enforced by the database constraint rather than a prior
    lookup, so two simultaneous registrations of one email cannot both succeed.
    """
    user = User(email=email, password_hash=hash_password(password), role=ROLE_USER)
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if violates_constraint(error, EMAIL_CONSTRAINT):
            raise EmailAlreadyRegistered("An account with this email already exists") from None
        raise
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


def ensure_admin(session: Session, email: str, password: str) -> str:
    """Make sure an admin with this email exists; safe to run repeatedly.

    Returns "created" for a new admin, "promoted" when an existing regular
    user becomes an admin (their password is left as it is), or "unchanged".
    Raises ValueError if the email or password breaks the registration rules.
    """
    credentials = RegisterRequest(email=email, password=password)
    user = session.scalars(select(User).where(User.email == credentials.email)).one_or_none()
    if user is None:
        session.add(
            User(
                email=credentials.email,
                password_hash=hash_password(credentials.password),
                role=ROLE_ADMIN,
            )
        )
        outcome = "created"
    elif user.role != ROLE_ADMIN:
        user.role = ROLE_ADMIN
        outcome = "promoted"
    else:
        return "unchanged"
    session.commit()
    return outcome
