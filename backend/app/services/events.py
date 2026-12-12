"""Event management rules."""

from sqlalchemy.orm import Session

from app.models import Event
from app.schemas import EventCreate


def create_event(session: Session, data: EventCreate) -> Event:
    """Add an event with every seat available."""
    event = Event(**data.model_dump(), available_seats=data.total_seats)
    session.add(event)
    session.commit()
    session.refresh(event)
    return event
