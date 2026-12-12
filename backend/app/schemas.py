"""Pydantic request and response models for the HTTP API."""

import re
import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

# A deliberately simple shape check: something@something.tld with no spaces.
# Deliverability is out of scope, so no extra validation library is needed.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def _normalise_email(email: str) -> str:
    """Emails are compared trimmed and lowercase everywhere."""
    return email.strip().lower()


def _require_email_shape(email: str) -> str:
    if not EMAIL_PATTERN.match(email):
        raise ValueError("Enter a valid email address")
    return email


NormalisedEmail = Annotated[str, AfterValidator(_normalise_email)]
ValidEmail = Annotated[NormalisedEmail, AfterValidator(_require_email_shape)]


class RegisterRequest(BaseModel):
    """Registration input. Unknown fields such as `role` are ignored."""

    email: ValidEmail
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)


class LoginRequest(BaseModel):
    """Login input. Only presence is checked, so a malformed password is
    simply wrong rather than a validation error that hints at the rules."""

    email: NormalisedEmail
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
