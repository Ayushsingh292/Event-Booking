"""Request dependencies: the clock, the authenticated caller and their role."""

from datetime import UTC, datetime

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.errors import Forbidden, NotAuthenticated
from app.models import ROLE_ADMIN, User
from app.security import decode_access_token



def get_now() -> datetime:
    """The current time in UTC. Business rules take time from here so tests
    can freeze it by overriding this dependency."""
    return datetime.now(UTC)


# auto_error=False so a missing or non-Bearer header reaches our own error body.
_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: Session = Depends(get_session),
) -> User:
    """The user identified by the Bearer token, loaded fresh from the database
    so that role changes and deleted accounts take effect immediately."""
    user_id = decode_access_token(credentials.credentials) if credentials else None
    user = session.get(User, user_id) if user_id else None
    if user is None:
        raise NotAuthenticated("A valid access token is required")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != ROLE_ADMIN:
        raise Forbidden("Only admins can perform this action")
    return user
