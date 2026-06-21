"""HTTP routes for the initial application surface."""

from fastapi import APIRouter

from devmentor import __version__
from devmentor.core.config import get_settings

router = APIRouter()


@router.get("/")
def read_root() -> dict[str, str]:
    """Return basic service metadata."""
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": __version__,
        "status": "ready",
    }


@router.get("/health")
def read_health() -> dict[str, str]:
    """Return a minimal health response."""
    return {"status": "ok"}
