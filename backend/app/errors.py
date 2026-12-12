"""Error responses in one consistent shape.

Every error the API returns looks like:
    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def error_response(
    status_code: int, code: str, message: str, details: list[dict[str, Any]] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details or []}},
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


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)
