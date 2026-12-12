"""Pydantic request and response models for the HTTP API."""

import re
import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StrictInt,
    StringConstraints,
    ValidationInfo,
    field_serializer,
    field_validator,
)

from app.models import EVENT_CATEGORIES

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


# Upper bounds keep values inside the database's integer columns.
MAX_PRICE_PAISE = 1_000_000_000  # ₹1 crore per ticket
MAX_SEATS = 1_000_000

EventCode = Annotated[
    str,
    # The pattern is checked before uppercasing, so it accepts either case.
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9_-]{1,32}$"),
]
EventText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
EventCategory = Literal[EVENT_CATEGORIES]
PricePaise = Annotated[StrictInt, Field(ge=0, le=MAX_PRICE_PAISE)]
SeatCount = Annotated[StrictInt, Field(ge=1, le=MAX_SEATS)]


class EventCreate(BaseModel):
    """New event input. Numbers must be real JSON integers (no "10", 2.5 or
    true), and starts_at must carry a UTC offset so it is unambiguous."""

    code: EventCode
    name: EventText
    venue: EventText
    category: EventCategory
    starts_at: AwareDatetime
    price_paise: PricePaise
    total_seats: SeatCount



class EventUpdate(BaseModel):
    """A full replacement of an event's editable details. Seats are not here:
    they change only through add-seats, bookings and cancellations. Unknown
    fields are rejected so a seat change is never silently ignored."""

    model_config = ConfigDict(extra="forbid")

    code: EventCode
    name: EventText
    venue: EventText
    category: EventCategory
    starts_at: AwareDatetime
    price_paise: PricePaise


class AddSeats(BaseModel):
    seats: SeatCount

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


class EventPage(BaseModel):
    items: list[EventOut]
    total: int
    page: int
    page_size: int


def _blank_to_none(text: str) -> str | None:
    return text or None


# A search term is trimmed; a blank term means "no filter".
SearchText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=200), AfterValidator(_blank_to_none)
]


class EventSearch(BaseModel):
    """Optional search filters; every one given must match."""

    name: SearchText | None = None
    venue: SearchText | None = None
    category: EventCategory | None = None
    # Query strings are text, so these parse "500" as 500 (but not "10.5").
    min_price: Annotated[int, Field(ge=0, le=MAX_PRICE_PAISE)] | None = None
    max_price: Annotated[int, Field(ge=0, le=MAX_PRICE_PAISE)] | None = None

    @field_validator("max_price")
    @classmethod
    def _max_price_not_below_min(cls, max_price: int | None, info: ValidationInfo) -> int | None:
        min_price = info.data.get("min_price")
        if max_price is not None and min_price is not None and max_price < min_price:
            raise ValueError("max_price must not be less than min_price")
        return max_price

    # Calendar days in India Standard Time; both ends are included.
    date_from: date | None = None
    date_to: date | None = None

    @field_validator("date_to")
    @classmethod
    def _date_to_not_before_from(cls, date_to: date | None, info: ValidationInfo) -> date | None:
        date_from = info.data.get("date_from")
        if date_to is not None and date_from is not None and date_to < date_from:
            raise ValueError("date_to must not be before date_from")
        return date_to


# Times always go out in UTC, whatever the database session's time zone.
UtcDatetime = Annotated[datetime, PlainSerializer(lambda value: value.astimezone(UTC))]


class BookingCreate(BaseModel):
    """Tickets must be a real JSON integer of at least 1 (no "2", 2.5 or true)."""

    tickets: SeatCount


class BookingEventOut(BaseModel):
    """The parts of an event a booking needs to show."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    venue: str
    starts_at: UtcDatetime


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tickets: int
    unit_price_paise: int
    total_price_paise: int
    status: str
    cancellation_reason: str | None
    created_at: UtcDatetime
    cancelled_at: UtcDatetime | None
    event: BookingEventOut
