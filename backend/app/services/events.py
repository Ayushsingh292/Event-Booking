"""Event management rules."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.errors import StartTimeNotInFuture
from app.models import Event
from app.schemas import EventCreate


def create_event(session: Session, data: EventCreate, now: datetime) -> Event:
    """Add an event with every seat available. It must start after `now`."""
    if data.starts_at <= now:
        raise StartTimeNotInFuture("An event must start in the future")
    event = Event(**data.model_dump(), available_seats=data.total_seats)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event
