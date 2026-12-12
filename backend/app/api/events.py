"""Event endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_now, require_admin
from app.db import get_session
from app.models import User
from app.schemas import EventCreate, EventOut
from app.services import events as event_service

router = APIRouter(prefix="/events", tags=["events"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    _admin: User = Depends(require_admin),
) -> EventOut:
    """Add a new event (admin only)."""
    return EventOut.model_validate(event_service.create_event(session, payload, now))
