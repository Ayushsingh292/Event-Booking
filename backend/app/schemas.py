"""Pydantic request and response models for the HTTP API."""

import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

# A deliberately simple shape check: something@something.tld with no spaces.
# Deliverability is out of scope, so no extra validation library is needed.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


class RegisterRequest(BaseModel):
    """Registration input. Unknown fields such as `role` are ignored."""

    email: str
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, email: str) -> str:
        email = email.strip().lower()
        if not EMAIL_PATTERN.match(email):
            raise ValueError("Enter a valid email address")
        return email


class LoginRequest(BaseModel):
    """Login input. Only presence is checked, so a malformed password is
    simply wrong rather than a validation error that hints at the rules."""

    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalise_email(cls, email: str) -> str:
        return email.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
