"""Application factory for the Event Ticket Booking API."""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Build and configure the FastAPI application.

    Using a factory keeps app construction explicit and lets tests build a
    fresh instance with their own dependency overrides.
    """
    return FastAPI(title="Event Ticket Booking API", version="0.1.0")


app = create_app()
