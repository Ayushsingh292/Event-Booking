"""Booking rules. Seats are claimed with one conditional UPDATE, so the
database, not application code, prevents overselling."""

import uuid
from datetime import datetime
from typing import NoReturn

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.errors import (
    BookingAlreadyCancelled,
    BookingNotFound,
    EventAlreadyStarted,
    EventNotFound,
    NotEnoughSeats,
)
from app.models import (
    BOOKING_CANCELLED,
    BOOKING_CONFIRMED,
    CANCELLED_BY_USER,
    Booking,
    Event,
    User,
)


def book_tickets(
    session: Session, user: User, event_id: uuid.UUID, tickets: int, now: datetime
) -> Booking:
    """Claim seats and record the booking in one transaction.

    The UPDATE only matches a live, unstarted event with enough seats left, and
    PostgreSQL re-checks that condition after any concurrent update of the same
    row, so two requests can never both take the last seat.
    """
    unit_price = session.execute(
        update(Event)
        .where(
            Event.id == event_id,
            Event.deleted_at.is_(None),
            Event.starts_at > now,
            Event.available_seats >= tickets,
        )
        .values(available_seats=Event.available_seats - tickets)
        .returning(Event.price_paise)
    ).scalar_one_or_none()
    if unit_price is None:
        session.rollback()
        _explain_refusal(session, event_id, now)
    booking = Booking(
        user_id=user.id,
        event_id=event_id,
        tickets=tickets,
        unit_price_paise=unit_price,
        total_price_paise=tickets * unit_price,
        created_at=now,
    )
    session.add(booking)
    session.commit()
    session.refresh(booking)
    return booking


def _explain_refusal(session: Session, event_id: uuid.UUID, now: datetime) -> NoReturn:
    """The seat UPDATE matched nothing: work out which condition failed."""
    event = session.get(Event, event_id)
    if event is None or event.deleted_at is not None:
        raise EventNotFound("Event not found")
    if event.starts_at <= now:
        raise EventAlreadyStarted("An event that has started cannot be booked")
    seats = event.available_seats
    raise NotEnoughSeats(f"Only {seats} seat{'' if seats == 1 else 's'} left")


def list_user_bookings(session: Session, user: User) -> list[Booking]:
    """Every booking the user has made, cancelled ones included, newest first."""
    return list(
        session.scalars(
            select(Booking)
            .where(Booking.user_id == user.id)
            .options(joinedload(Booking.event))
            .order_by(Booking.created_at.desc(), Booking.id.desc())
        )
    )


def cancel_booking(
    session: Session, user: User, booking_id: uuid.UUID, now: datetime
) -> Booking:
    """Cancel the user's own confirmed booking and give its seats back.

    The status change is conditional, and seats are restored only if it changed
    a row, so two simultaneous cancellations restore the seats once.
    """
    cancelled = session.execute(
        update(Booking)
        .where(
            Booking.id == booking_id,
            Booking.user_id == user.id,
            Booking.status == BOOKING_CONFIRMED,
            # A deleted event's bookings are already cancelled, so only the
            # start time needs checking here.
            Booking.event_id.in_(select(Event.id).where(Event.starts_at > now)),
        )
        .values(status=BOOKING_CANCELLED, cancellation_reason=CANCELLED_BY_USER, cancelled_at=now)
        .returning(Booking.event_id, Booking.tickets)
    ).one_or_none()
    if cancelled is None:
        session.rollback()
        _explain_cancel_refusal(session, user, booking_id)
    session.execute(
        update(Event)
        .where(Event.id == cancelled.event_id)
        .values(available_seats=Event.available_seats + cancelled.tickets)
    )
    session.commit()
    booking = session.get(Booking, booking_id)
    session.refresh(booking)
    return booking


def _explain_cancel_refusal(session: Session, user: User, booking_id: uuid.UUID) -> NoReturn:
    """The cancelling UPDATE matched nothing: work out which condition failed.

    Someone else's booking is reported as missing, so its existence is not revealed.
    """
    booking = session.get(Booking, booking_id)
    if booking is None or booking.user_id != user.id:
        raise BookingNotFound("Booking not found")
    if booking.status == BOOKING_CANCELLED:
        raise BookingAlreadyCancelled("This booking is already cancelled")
    raise EventAlreadyStarted("A booking cannot be cancelled once its event has started")
