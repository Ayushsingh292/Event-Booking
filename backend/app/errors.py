"""Error responses in one consistent shape.

Every error the API returns looks like:
    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """A business-rule failure. Services raise these; they know nothing about HTTP."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "APP_ERROR"
    headers: dict[str, str] | None = None

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class EmailAlreadyRegistered(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "EMAIL_ALREADY_REGISTERED"


class InvalidCredentials(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "INVALID_CREDENTIALS"


class NotAuthenticated(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "NOT_AUTHENTICATED"
    headers = {"WWW-Authenticate": "Bearer"}


class Forbidden(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "FORBIDDEN"


class StartTimeNotInFuture(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "START_TIME_NOT_IN_FUTURE"


class EventCodeTaken(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "EVENT_CODE_TAKEN"


class EventNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "EVENT_NOT_FOUND"


class EventAlreadyStarted(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "EVENT_ALREADY_STARTED"


class SeatLimitExceeded(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "SEAT_LIMIT_EXCEEDED"


class NotEnoughSeats(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "NOT_ENOUGH_SEATS"


class BookingNotFound(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "BOOKING_NOT_FOUND"


class BookingAlreadyCancelled(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "BOOKING_ALREADY_CANCELLED"


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details or []}},
        headers=headers,
    )


def _field_name(location: tuple[Any, ...]) -> str:
    """Turn a Pydantic error location such as ("body", "email") into "email"."""
    parts = [str(part) for part in location if part not in ("body", "query", "path")]
    return ".".join(parts) or str(location[0])


async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": _field_name(err["loc"]), "message": err["msg"]} for err in exc.errors()]
    return error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT, "VALIDATION_ERROR", "Request validation failed", details
    )


async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, headers=exc.headers)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(AppError, handle_app_error)
