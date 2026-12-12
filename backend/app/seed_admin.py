"""Create the first admin account.

Usage (from backend/):  python -m app.seed_admin

Reads ADMIN_EMAIL and ADMIN_PASSWORD from the environment (or backend/.env)
and connects through the direct database URL, like migrations do.
"""

import os
import sys
from collections.abc import Mapping

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.config import load_env_file, migration_database_url
from app.services.auth import ensure_admin

REQUIRED_VARIABLES = ("ADMIN_EMAIL", "ADMIN_PASSWORD")

OUTCOME_MESSAGES = {
    "created": "Created admin {email}.",
    "promoted": "Promoted existing user {email} to admin; their password was not changed.",
    "unchanged": "{email} is already an admin; nothing to do.",
}


def main(environ: Mapping[str, str] | None = None) -> int:
    if environ is None:
        load_env_file()
        environ = os.environ

    missing = [name for name in REQUIRED_VARIABLES if not environ.get(name)]
    if missing:
        print(f"Set {', '.join(missing)} before running the seed command.", file=sys.stderr)
        return 1

    email, password = environ["ADMIN_EMAIL"], environ["ADMIN_PASSWORD"]
    engine = create_engine(migration_database_url(), poolclass=NullPool)
    try:
        with Session(engine) as session:
            outcome = ensure_admin(session, email, password)
    except ValidationError as error:
        reasons = "; ".join(f"{err['loc'][0]}: {err['msg']}" for err in error.errors())
        print(f"Invalid admin credentials. {reasons}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    print(OUTCOME_MESSAGES[outcome].format(email=email.strip().lower()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
