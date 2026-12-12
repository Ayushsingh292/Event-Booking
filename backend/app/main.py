"""Application factory for the Event Ticket Booking API."""

from fastapi import FastAPI

from app.api import auth, bookings, events, health
from app.errors import register_error_handlers

API_PREFIX = "/api"


def create_app() -> FastAPI:
    """Build and configure the FastAPI application.

    Using a factory keeps app construction explicit and lets tests build a
    fresh instance with their own dependency overrides.
    """
    app = FastAPI(title="Event Ticket Booking API", version="0.1.0")
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(events.router, prefix=API_PREFIX)
    app.include_router(bookings.router, prefix=API_PREFIX)
    return app


app = create_app()
