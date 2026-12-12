"""Shared pytest fixtures."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """An HTTP client bound to a freshly built application instance."""
    return TestClient(create_app())
