"""Event endpoints."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_now, require_admin
from app.db import get_session
from app.models import User
from app.schemas import AddSeats, EventCreate, EventOut, EventPage, EventSearch, EventUpdate
from app.services import events as event_service

router = APIRouter(prefix="/events", tags=["events"])

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_PAGE = 100_000  # keeps the OFFSET well inside PostgreSQL's bigint range

PageNumber = Annotated[int, Query(ge=1, le=MAX_PAGE)]
PageSize = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]


def _event_page(
    session: Session, now: datetime, filters: EventSearch, page: int, page_size: int
) -> EventPage:
    events, total = event_service.search_events(session, now, filters, page, page_size)
    return EventPage(
        items=[EventOut.model_validate(event) for event in events],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("")
def list_events(
    page: PageNumber = 1,
    page_size: PageSize = DEFAULT_PAGE_SIZE,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _user: User = Depends(get_current_user),
) -> EventPage:
    """Upcoming events, soonest first (any logged-in user)."""
    return _event_page(session, now, EventSearch(), page, page_size)


@router.get("/search")
def search_events(
    filters: Annotated[EventSearch, Query()],
    page: PageNumber = 1,
    page_size: PageSize = DEFAULT_PAGE_SIZE,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _user: User = Depends(get_current_user),
) -> EventPage:
    """Events matching every filter given, soonest first (any logged-in user)."""
    return _event_page(session, now, filters, page, page_size)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _admin: User = Depends(require_admin),
) -> EventOut:
    """Add a new event (admin only)."""
    return EventOut.model_validate(event_service.create_event(session, payload, now))


@router.put("/{event_id}")
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdate,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _admin: User = Depends(require_admin),
) -> EventOut:
    """Replace an event's details (admin only). Seats cannot be changed here."""
    return EventOut.model_validate(event_service.update_event(session, event_id, payload, now))


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _admin: User = Depends(require_admin),
) -> Response:
    """Cancel an event that has not started (admin only)."""
    event_service.delete_event(session, event_id, now)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{event_id}/add-seats")
def add_seats(
    event_id: uuid.UUID,
    payload: AddSeats,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _admin: User = Depends(require_admin),
) -> EventOut:
    """Add seats to an event that has not started (admin only)."""
    return EventOut.model_validate(
        event_service.add_seats(session, event_id, payload.seats, now)
    )
