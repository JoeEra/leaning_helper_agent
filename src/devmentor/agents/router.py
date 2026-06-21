"""Routing helpers for the controlled learning graph."""

from devmentor.agents.state import LearningGraphState


def route_after_load(state: LearningGraphState) -> str:
    """Route loaded sessions either to presentation or feedback handling."""
    if state.get("feedback"):
        return "classify_feedback"
    return "retrieve_context"


def route_after_feedback_classification(state: LearningGraphState) -> str:
    """Route based on feedback class."""
    feedback_type = state.get("feedback_type", "unknown")
    if feedback_type == "done":
        return "evaluate_step"
    if feedback_type == "error":
        return "debug"
    if feedback_type == "stuck":
        return "hint"
    if feedback_type == "confused":
        return "theory"
    if feedback_type == "skip_request":
        return "step_guard"
    return "present_step"


def route_after_step_guard(state: LearningGraphState) -> str:
    """Only allow advancing when the current step has passed."""
    if state.get("can_advance"):
        return "advance_step"
    return "end"
