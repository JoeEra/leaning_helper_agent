"""LangGraph implementation for controlled learning sessions."""

from langgraph.graph import END, StateGraph
from sqlalchemy.engine import Engine

from devmentor.agents.nodes import LearningGraphNodes
from devmentor.agents.router import (
    route_after_feedback_classification,
    route_after_load,
    route_after_step_guard,
)
from devmentor.agents.state import LearningGraphState
from devmentor.tutor.base import TutorLLM


class LearningGraph:
    """Build and run the Devmentor controlled learning graph."""

    def __init__(self, engine: Engine | None = None, llm: TutorLLM | None = None) -> None:
        self.nodes = LearningGraphNodes(engine=engine, llm=llm)
        self.app = self.build()

    def build(self):
        """Build and compile the LangGraph app."""
        graph = StateGraph(LearningGraphState)
        graph.add_node("load_session", self.nodes.load_session_node)
        graph.add_node("retrieve_context", self.nodes.retrieve_context_node)
        graph.add_node("present_step", self.nodes.present_step_node)
        graph.add_node("classify_feedback", self.nodes.classify_feedback_node)
        graph.add_node("evaluate_step", self.nodes.evaluate_step_node)
        graph.add_node("debug", self.nodes.debug_node)
        graph.add_node("hint", self.nodes.hint_node)
        graph.add_node("theory", self.nodes.theory_node)
        graph.add_node("step_guard", self.nodes.step_guard_node)
        graph.add_node("advance_step", self.nodes.advance_step_node)
        graph.add_node("update_memory", self.nodes.update_memory_node)
        graph.add_node("end", self.nodes.end_node)

        graph.set_entry_point("load_session")
        graph.add_conditional_edges(
            "load_session",
            route_after_load,
            {
                "retrieve_context": "retrieve_context",
                "classify_feedback": "classify_feedback",
            },
        )
        graph.add_edge("retrieve_context", "present_step")
        graph.add_edge("present_step", "end")
        graph.add_conditional_edges(
            "classify_feedback",
            route_after_feedback_classification,
            {
                "evaluate_step": "evaluate_step",
                "debug": "debug",
                "hint": "hint",
                "theory": "theory",
                "step_guard": "step_guard",
                "present_step": "present_step",
            },
        )
        graph.add_edge("evaluate_step", "step_guard")
        graph.add_conditional_edges(
            "step_guard",
            route_after_step_guard,
            {
                "advance_step": "advance_step",
                "end": "end",
            },
        )
        graph.add_edge("advance_step", "update_memory")
        graph.add_edge("update_memory", "end")
        graph.add_edge("debug", "end")
        graph.add_edge("hint", "end")
        graph.add_edge("theory", "end")
        graph.add_edge("end", END)
        return graph.compile()

    def start_session(
        self,
        user_goal: str,
        user_id: str = "default_user",
    ) -> LearningGraphState:
        """Start a learning session and return the first step."""
        return self.app.invoke({"user_goal": user_goal, "user_id": user_id})

    def handle_feedback(self, session_id: str, feedback: str) -> LearningGraphState:
        """Handle feedback for an existing session."""
        return self.app.invoke({"session_id": session_id, "feedback": feedback})
