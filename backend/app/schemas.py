"""Pydantic request and response models for the HTTP API."""

import uuid

from pydantic import BaseModel, ConfigDict, field_validator


class RegisterRequest(BaseModel):
    """Registration input. Unknown fields such as `role` are ignored."""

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
