"""Database engine and per-request sessions.

The engine is built for serverless hosting: NullPool means no connection
outlives a request (the hosted provider's PgBouncer does the pooling), and
psycopg's prepared statements are disabled because PgBouncer in transaction
mode does not support them.
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        poolclass=NullPool,
        connect_args={"prepare_threshold": None},
    )


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a session that is closed after the request."""
    with Session(get_engine()) as session:
        yield session


def violates_constraint(error: IntegrityError, constraint_name: str) -> bool:
    """Whether a failed write broke the named database constraint."""
    diagnostics = getattr(error.orig, "diag", None)
    return getattr(diagnostics, "constraint_name", None) == constraint_name
