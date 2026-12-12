"""Event management rules."""

from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import violates_constraint
from app.errors import EventCodeTaken, StartTimeNotInFuture
from app.models import Event
from app.schemas import EventCreate

EVENT_CODE_CONSTRAINT = "uq_events_code"


def create_event(session: Session, data: EventCreate, now: datetime) -> Event:
    """Add an event with every seat available. It must start after `now`.

    Code uniqueness is enforced by the database's unique constraint, which
    also covers soft-deleted events, so their codes stay reserved.
    """
    if data.starts_at <= now:
        raise StartTimeNotInFuture("An event must start in the future")
    event = Event(**data.model_dump(), available_seats=data.total_seats)
    session.add(event)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if violates_constraint(error, EVENT_CODE_CONSTRAINT):
            raise EventCodeTaken(f"Event code {data.code} is already in use") from None
        raise
    session.refresh(event)
    return event


def _upcoming_events(now: datetime) -> Select[tuple[Event]]:
    """Events users can still book: not deleted and not yet started."""
    return select(Event).where(Event.deleted_at.is_(None), Event.starts_at > now)


def list_upcoming_events(
    session: Session, now: datetime, page: int, page_size: int
) -> tuple[list[Event], int]:
    """One page of upcoming events, soonest first, plus the total count.

    Ordering ends with the id so pages are stable when start times tie.
    """
    query = _upcoming_events(now)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    events = session.scalars(
        query.order_by(Event.starts_at, Event.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(events), total
