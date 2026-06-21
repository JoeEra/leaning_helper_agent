"""HTTP routes for the complete Devmentor workflow."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from devmentor.services.workflow import WorkflowService

router = APIRouter(tags=["workflow"])


class LoadRepoRequest(BaseModel):
    """Request body for repository loading."""

    source: str
    reuse_existing: bool = True


class IndexRepoRequest(BaseModel):
    """Request body for repository indexing."""

    repo_id: str


class PlanRequest(BaseModel):
    """Request body for route planning."""

    repo_id: str = ""
    goal: str


class StartSessionRequest(BaseModel):
    """Request body for starting a learning session."""

    route_id: str | None = None
    goal: str | None = None
    user_id: str = "default_user"


class FeedbackRequest(BaseModel):
    """Request body for learning feedback."""

    session_id: str
    feedback: str
    error_log: str = ""


@router.post("/repos/load")
def load_repo(request: LoadRepoRequest) -> dict[str, Any]:
    """Load and scan a repository."""
    try:
        result = WorkflowService().load_repo(
            source=request.source,
            reuse_existing=request.reuse_existing,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "repo_id": result.repo_id,
        "local_path": result.local_path,
        "markdown_files": result.markdown_files,
        "code_files": result.code_files,
        "interview_files": result.interview_files,
        "answer_files": result.answer_files,
        "faq_files": result.faq_files,
    }


@router.post("/repos/index")
def index_repo(request: IndexRepoRequest) -> dict[str, Any]:
    """Parse and index a loaded repository."""
    try:
        return WorkflowService().index_repo(repo_id=request.repo_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/plans")
def plan_route(request: PlanRequest) -> dict[str, Any]:
    """Create a learning route."""
    try:
        return WorkflowService().plan(goal=request.goal, repo_id=request.repo_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sessions/start")
def start_session(request: StartSessionRequest) -> dict[str, Any]:
    """Start a learning session."""
    try:
        return WorkflowService().start_session(
            goal=request.goal,
            route_id=request.route_id,
            user_id=request.user_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sessions/feedback")
def feedback(request: FeedbackRequest) -> dict[str, Any]:
    """Submit feedback for the current learning step."""
    try:
        return WorkflowService().handle_feedback(
            session_id=request.session_id,
            feedback=request.feedback,
            error_log=request.error_log,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
