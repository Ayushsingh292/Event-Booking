"""Pydantic request and response models for the HTTP API."""

import re
import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_serializer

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


Trimmed = Annotated[str, AfterValidator(str.strip)]
EventCode = Annotated[str, AfterValidator(lambda code: code.strip().upper())]


class EventCreate(BaseModel):
    code: EventCode
    name: Trimmed
    venue: Trimmed
    category: str
    starts_at: datetime
    price_paise: int
    total_seats: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    price_paise: int
    total_seats: int
    available_seats: int

    @field_serializer("starts_at")
    def serialise_in_utc(self, starts_at: datetime) -> datetime:
        """Always UTC on the wire, whatever the database session's time zone."""
        return starts_at.astimezone(UTC)
