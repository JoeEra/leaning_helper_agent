"""FastAPI application entry point."""

from fastapi import FastAPI

from devmentor import __version__
from devmentor.api.routes import router as api_router
from devmentor.api.routes_interview import router as interview_router
from devmentor.api.routes_profile import router as profile_router
from devmentor.api.routes_ui import router as ui_router
from devmentor.api.routes_workflow import router as workflow_router
from devmentor.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version=__version__,
    )
    application.include_router(api_router)
    application.include_router(workflow_router)
    application.include_router(profile_router)
    application.include_router(interview_router)
    application.include_router(ui_router)
    return application


app = create_app()
