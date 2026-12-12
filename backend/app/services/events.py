"""Event management rules."""

import uuid
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import Select, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import violates_constraint
from app.errors import (
    EventAlreadyStarted,
    EventCodeTaken,
    EventNotFound,
    SeatLimitExceeded,
    StartTimeNotInFuture,
)
from app.models import (
    BOOKING_CANCELLED,
    BOOKING_CONFIRMED,
    CANCELLED_WITH_EVENT,
    Booking,
    Event,
)
from app.schemas import MAX_SEATS, EventCreate, EventSearch, EventUpdate

EVENT_CODE_CONSTRAINT = "uq_events_code"

# The zone the app displays times in; search dates are calendar days here.
IST = timezone(timedelta(hours=5, minutes=30), "IST")


def _require_future_start(starts_at: datetime, now: datetime) -> None:
    if starts_at <= now:
        raise StartTimeNotInFuture("An event must start in the future")


def _commit_unless_code_taken(session: Session, code: str) -> None:
    """Commit, turning a clash on the unique code into EventCodeTaken.

    The constraint also covers soft-deleted events, so their codes stay reserved.
    """
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if violates_constraint(error, EVENT_CODE_CONSTRAINT):
            raise EventCodeTaken(f"Event code {code} is already in use") from None
        raise


def create_event(session: Session, data: EventCreate, now: datetime) -> Event:
    """Add an event with every seat available. It must start after `now`."""
    _require_future_start(data.starts_at, now)
    event = Event(**data.model_dump(), available_seats=data.total_seats)
    session.add(event)
    _commit_unless_code_taken(session, data.code)
    session.refresh(event)
    return event


def _get_changeable_event(session: Session, event_id: uuid.UUID, now: datetime) -> Event:
    """The event, row-locked until commit so concurrent changes queue up.

    A soft-deleted event is treated as missing; one that has started can no
    longer be changed.
    """
    event = session.get(Event, event_id, with_for_update=True)
    if event is None or event.deleted_at is not None:
        raise EventNotFound("Event not found")
    if event.starts_at <= now:
        raise EventAlreadyStarted("An event that has started cannot be changed")
    return event


def update_event(
    session: Session, event_id: uuid.UUID, data: EventUpdate, now: datetime
) -> Event:
    """Replace an event's editable details. Seat counts are never touched,
    and the start time must stay in the future."""
    event = _get_changeable_event(session, event_id, now)
    _require_future_start(data.starts_at, now)
    for field, value in data.model_dump().items():
        setattr(event, field, value)
    _commit_unless_code_taken(session, data.code)
    session.refresh(event)
    return event


def delete_event(session: Session, event_id: uuid.UUID, now: datetime) -> None:
    """Soft-delete an event that has not started, cancelling its confirmed
    bookings in the same transaction. Seats are not restored: the event is gone.

    The row is kept, so its code stays reserved and bookings keep pointing at
    it. The row lock taken here makes a simultaneous booking wait, then fail
    because the event is deleted, so no booking can slip in afterwards.
    """
    event = _get_changeable_event(session, event_id, now)
    event.deleted_at = now
    session.execute(
        update(Booking)
        .where(Booking.event_id == event_id, Booking.status == BOOKING_CONFIRMED)
        .values(
            status=BOOKING_CANCELLED, cancellation_reason=CANCELLED_WITH_EVENT, cancelled_at=now
        )
    )
    session.commit()


def add_seats(session: Session, event_id: uuid.UUID, seats: int, now: datetime) -> Event:
    """Grow an event's capacity: total and available seats rise together."""
    event = _get_changeable_event(session, event_id, now)
    if event.total_seats + seats > MAX_SEATS:
        raise SeatLimitExceeded(f"An event can have at most {MAX_SEATS:,} seats")
    event.total_seats += seats
    event.available_seats += seats
    session.commit()
    session.refresh(event)
    return event


def _contains(term: str) -> str:
    """An ILIKE pattern matching `term` anywhere, with its wildcards taken literally."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _matching_events(now: datetime, filters: EventSearch) -> Select[tuple[Event]]:
    """The one query behind both the event list and search.

    Deleted events never match. Events that have started are hidden unless
    `date_from` is given, in which case it is the only lower bound.
    """
    query = select(Event).where(Event.deleted_at.is_(None))
    if filters.date_from:
        query = query.where(Event.starts_at >= datetime.combine(filters.date_from, time.min, IST))
    else:
        query = query.where(Event.starts_at > now)
    if filters.date_to:
        # The last microsecond of the day, which also avoids overflowing at 9999-12-31.
        query = query.where(Event.starts_at <= datetime.combine(filters.date_to, time.max, IST))
    if filters.name:
        query = query.where(Event.name.ilike(_contains(filters.name), escape="\\"))
    if filters.venue:
        query = query.where(Event.venue.ilike(_contains(filters.venue), escape="\\"))
    if filters.category:
        query = query.where(Event.category == filters.category)
    if filters.min_price is not None:
        query = query.where(Event.price_paise >= filters.min_price)
    if filters.max_price is not None:
        query = query.where(Event.price_paise <= filters.max_price)
    return query


def search_events(
    session: Session, now: datetime, filters: EventSearch, page: int, page_size: int
) -> tuple[list[Event], int]:
    """One page of matching events, soonest first, plus the total count.

    Ordering ends with the id so pages are stable when start times tie.
    """
    query = _matching_events(now, filters)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    events = session.scalars(
        query.order_by(Event.starts_at, Event.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(events), total
