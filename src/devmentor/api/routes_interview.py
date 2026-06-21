"""HTTP routes for interview practice."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from devmentor.services.workflow import WorkflowService

router = APIRouter(prefix="/interview", tags=["interview"])


class NextQuestionRequest(BaseModel):
    """Request body for selecting one interview question."""

    user_id: str
    repo_id: str = "hello-agents"
    learned_topics: list[str] = Field(default_factory=list)


class SubmitAnswerRequest(BaseModel):
    """Request body for evaluating one interview answer."""

    user_id: str
    question_record_id: str
    answer: str


@router.post("/next-question")
def next_question(request: NextQuestionRequest) -> dict[str, object]:
    """Return one interview question."""
    try:
        return WorkflowService().next_interview_question(
            user_id=request.user_id,
            repo_id=request.repo_id,
            learned_topics=request.learned_topics,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/answer")
def submit_answer(request: SubmitAnswerRequest) -> dict[str, object]:
    """Evaluate an interview answer and update profile memory."""
    try:
        return WorkflowService().answer_interview_question(
            user_id=request.user_id,
            question_record_id=request.question_record_id,
            answer=request.answer,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
