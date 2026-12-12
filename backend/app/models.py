"""SQLAlchemy ORM models."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLE_USER = "user"
ROLE_ADMIN = "admin"

EVENT_CATEGORIES = ("concert", "conference", "sports", "theatre", "other")

BOOKING_CONFIRMED = "confirmed"
BOOKING_CANCELLED = "cancelled"
CANCELLED_BY_USER = "user"
CANCELLED_WITH_EVENT = "event_cancelled"


class Base(DeclarativeBase):
    """Base class for all ORM models; its metadata drives Alembic migrations."""

    # Predictable constraint names keep migrations readable and reversible.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"role IN ('{ROLE_USER}', '{ROLE_ADMIN}')", name="role"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Stored trimmed and lowercase, so the unique constraint is case-insensitive.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default=ROLE_USER, server_default=ROLE_USER)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "category IN (" + ", ".join(f"'{c}'" for c in EVENT_CATEGORIES) + ")",
            name="category",
        ),
        CheckConstraint("price_paise >= 0", name="price_not_negative"),
        CheckConstraint(
            "available_seats >= 0 AND available_seats <= total_seats", name="seats_in_range"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Stored trimmed and uppercase, so the unique constraint is case-insensitive.
    # Soft-deleted events keep their row, so their codes stay reserved.
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    venue: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    # Integer paise avoids floating-point rounding in money.
    price_paise: Mapped[int] = mapped_column(Integer)
    total_seats: Mapped[int] = mapped_column(Integer)
    available_seats: Mapped[int] = mapped_column(Integer)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Booking(Base):
    """Tickets a user holds for an event. Prices are snapshots taken at booking time."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets > 0", name="tickets_positive"),
        CheckConstraint("unit_price_paise >= 0", name="unit_price_not_negative"),
        # bigint arithmetic so the check itself cannot overflow on large orders.
        CheckConstraint(
            "total_price_paise = tickets::bigint * unit_price_paise", name="total_price"
        ),
        CheckConstraint(
            f"status IN ('{BOOKING_CONFIRMED}', '{BOOKING_CANCELLED}')", name="status"
        ),
        CheckConstraint(
            f"cancellation_reason IN ('{CANCELLED_BY_USER}', '{CANCELLED_WITH_EVENT}')",
            name="cancellation_reason",
        ),
        # A reason and time exist exactly when the booking is cancelled.
        CheckConstraint(
            f"(status = '{BOOKING_CONFIRMED}' AND cancellation_reason IS NULL"
            " AND cancelled_at IS NULL)"
            f" OR (status = '{BOOKING_CANCELLED}' AND cancellation_reason IS NOT NULL"
            " AND cancelled_at IS NOT NULL)",
            name="cancellation_consistent",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id"), index=True)
    tickets: Mapped[int] = mapped_column(Integer)
    unit_price_paise: Mapped[int] = mapped_column(Integer)
    # Up to 1,000,000 tickets at ₹1 crore each would overflow a 32-bit integer.
    total_price_paise: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(10), default=BOOKING_CONFIRMED)
    cancellation_reason: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    event: Mapped[Event] = relationship()
