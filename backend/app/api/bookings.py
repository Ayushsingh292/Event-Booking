"""Booking endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_now
from app.db import get_session
from app.models import User
from app.schemas import BookingCreate, BookingOut
from app.services import bookings as booking_service

router = APIRouter(tags=["bookings"])


@router.get("/bookings/me")
def my_bookings(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[BookingOut]:
    """The logged-in user's bookings, newest first."""
    return [
        BookingOut.model_validate(booking)
        for booking in booking_service.list_user_bookings(session, user)
    ]


@router.post("/events/{event_id}/bookings", status_code=status.HTTP_201_CREATED)
def book_tickets(
    event_id: uuid.UUID,
    payload: BookingCreate,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    user: User = Depends(get_current_user),
) -> BookingOut:
    """Book tickets for an upcoming event (any logged-in user)."""
    booking = booking_service.book_tickets(session, user, event_id, payload.tickets, now)
    return BookingOut.model_validate(booking)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(
    booking_id: uuid.UUID,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    user: User = Depends(get_current_user),
) -> BookingOut:
    """Cancel one of your own bookings before its event starts."""
    return BookingOut.model_validate(
        booking_service.cancel_booking(session, user, booking_id, now)
    )
