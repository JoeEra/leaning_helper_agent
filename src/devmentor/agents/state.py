"""State model for the controlled learning LangGraph flow."""

from typing import Any, Literal, TypedDict

FeedbackType = Literal["done", "error", "stuck", "confused", "skip_request", "unknown"]


class LearningGraphState(TypedDict, total=False):
    """Mutable graph state passed between LangGraph nodes."""

    session_id: str
    user_id: str
    user_goal: str
    route_id: str
    current_step_index: int
    current_step_id: str
    current_step: dict[str, Any]
    total_steps: int
    feedback: str
    feedback_type: FeedbackType
    step_passed: bool
    can_advance: bool
    context: list[str]
    response: str
    tutor_response: dict[str, Any]
    status: str
