import pytest

from app.config import sqlalchemy_url


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgres://u:p@host/db?sslmode=require",
            "postgresql+psycopg://u:p@host/db?sslmode=require",
        ),
        (
            "postgresql://u:p@host/db?sslmode=require",
            "postgresql+psycopg://u:p@host/db?sslmode=require",
        ),
        (
            "postgresql+psycopg://u:p@localhost/db",
            "postgresql+psycopg://u:p@localhost/db",
        ),
    ],
)
def test_hosted_postgres_urls_use_the_psycopg_driver(given, expected):
    assert sqlalchemy_url(given) == expected
