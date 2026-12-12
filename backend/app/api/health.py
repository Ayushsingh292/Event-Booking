"""Liveness endpoint used by deployments and uptime checks."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is up and serving requests."""
    return {"status": "ok"}
