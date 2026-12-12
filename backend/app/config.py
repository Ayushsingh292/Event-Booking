"""Application settings, read from environment variables.

A local `backend/.env` file is loaded for convenience in development. Values
already present in the environment always win, so deployments and tests
control their own configuration.
"""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_env_file(path: Path = ENV_FILE) -> None:
    """Copy KEY=VALUE lines from `path` into os.environ without overriding."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def sqlalchemy_url(url: str) -> str:
    """Point plain Postgres URLs (as hosted providers give them) at psycopg 3."""
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            return "postgresql+psycopg://" + url.removeprefix(scheme)
    return url


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} must be set")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    access_token_minutes: int = 60


@lru_cache
def get_settings() -> Settings:
    load_env_file()
    return Settings(
        database_url=sqlalchemy_url(_require("DATABASE_URL")),
        jwt_secret=_require("JWT_SECRET"),
    )


def migration_database_url() -> str:
    """URL for migrations: the direct (unpooled) connection when one is configured."""
    load_env_file()
    return sqlalchemy_url(os.environ.get("DIRECT_DATABASE_URL") or _require("DATABASE_URL"))
