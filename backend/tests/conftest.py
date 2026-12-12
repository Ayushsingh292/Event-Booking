"""Shared pytest fixtures.

Tests run against a real PostgreSQL database. DATABASE_URL is forced to the
test database before the app reads its settings, so a developer's dev
database is never touched.
"""

import os
from collections.abc import Iterator
from pathlib import Path

LOCAL_TEST_DATABASE_URL = (
    "postgresql+psycopg://event_booking:event_booking@localhost:5432/event_booking_test"
)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or LOCAL_TEST_DATABASE_URL
os.environ.pop("DIRECT_DATABASE_URL", None)
os.environ["JWT_SECRET"] = "test-secret-at-least-32-bytes-long-for-hs256"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import get_engine, get_session  # noqa: E402
from app.main import create_app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def engine() -> Engine:
    """The test database engine, with the schema rebuilt from migrations once per run."""
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    return get_engine()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    """A session whose work is rolled back after each test.

    Commits made by application code become savepoint releases inside one
    outer transaction, which is discarded at the end of the test.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session: Session) -> TestClient:
    """An HTTP client whose requests use the test's rolled-back session."""
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session
    return TestClient(app)
