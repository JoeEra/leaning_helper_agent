"""LangGraph nodes for controlled learning sessions."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.engine import Engine

from devmentor.agents.state import FeedbackType, LearningGraphState
from devmentor.db.repositories import LearningRouteRepository, LearningSessionRepository
from devmentor.memory.long_term import LongTermMemory
from devmentor.planner.course_planner import LearningRoutePlanner
from devmentor.tutor.base import TutorLLM, TutorResponse
from devmentor.tutor.code_coach import CodeCoach
from devmentor.tutor.debug_coach import DebugCoach
from devmentor.tutor.theory_tutor import TheoryTutor


@dataclass
class LearningGraphNodes:
    """Node implementations with database-backed session persistence."""

    engine: Engine | None = None
    llm: TutorLLM | None = None

    def __post_init__(self) -> None:
        self.route_repository = LearningRouteRepository(engine=self.engine)
        self.session_repository = LearningSessionRepository(engine=self.engine)
        self.route_planner = LearningRoutePlanner(engine=self.engine)
        self.long_term_memory = LongTermMemory(engine=self.engine)
        self.theory_tutor = TheoryTutor(llm=self.llm)
        self.code_coach = CodeCoach(llm=self.llm)
        self.debug_coach = DebugCoach(llm=self.llm)

    def load_session_node(self, state: LearningGraphState) -> LearningGraphState:
        """Load an existing session or create a new one from user_goal."""
        session_id = state.get("session_id")
        if session_id:
            session = self.session_repository.get_session(session_id)
            if session is None:
                raise ValueError(f"Learning session does not exist: {session_id}")
            steps = self.route_repository.list_steps(session.route_id)
            current_step = steps[session.current_step_index]
            return {
                **state,
                "session_id": session.id,
                "user_id": session.user_id,
                "user_goal": session.user_goal,
                "route_id": session.route_id,
                "current_step_index": session.current_step_index,
                "current_step_id": current_step.id,
                "current_step": self._active_step_to_dict(current_step),
                "total_steps": len(steps),
                "status": session.status,
            }

        user_goal = state.get("user_goal")
        if not user_goal:
            raise ValueError("user_goal is required to start a learning session")
        user_id = state.get("user_id", "default_user")

        route = self.route_planner.plan(user_goal=user_goal, save=True)
        first_step = route.tasks[0].steps[0]
        new_session_id = f"session_{uuid.uuid4().hex}"
        self.session_repository.save_session(
            session_id=new_session_id,
            user_goal=user_goal,
            route_id=route.id,
            current_step_index=0,
            current_step_id=first_step.id,
            state={"started": True},
            user_id=user_id,
        )
        self._add_event(
            session_id=new_session_id,
            route_id=route.id,
            step_id=first_step.id,
            event_type="session_started",
        )
        return {
            **state,
            "session_id": new_session_id,
            "user_id": user_id,
            "user_goal": user_goal,
            "route_id": route.id,
            "current_step_index": 0,
            "current_step_id": first_step.id,
            "current_step": self._planned_step_to_dict(first_step),
            "total_steps": len(route.tasks[0].steps),
            "status": "ACTIVE",
        }

    def retrieve_context_node(self, state: LearningGraphState) -> LearningGraphState:
        """Attach related source context for the current step."""
        return {**state, "context": list(state["current_step"].get("related_sources", []))}

    def present_step_node(self, state: LearningGraphState) -> LearningGraphState:
        """Prepare the current step presentation response."""
        step = state["current_step"]
        self._add_event_from_state(
            state,
            event_type="step_presented",
            payload={"title": step["title"]},
        )
        return {**state, "response": self._format_step_presentation(step)}

    def classify_feedback_node(self, state: LearningGraphState) -> LearningGraphState:
        """Classify user feedback with MVP rules and development-step defaults."""
        feedback = state.get("feedback", "")
        feedback_type = self.classify_feedback(feedback, state.get("current_step"))
        self._add_event_from_state(
            state,
            event_type="feedback_classified",
            feedback=feedback,
            payload={"feedback_type": feedback_type},
        )
        return {**state, "feedback_type": feedback_type}

    def evaluate_step_node(self, state: LearningGraphState) -> LearningGraphState:
        """Evaluate whether the current step passed."""
        passed = state.get("feedback_type") == "done"
        self._add_event_from_state(
            state,
            event_type="step_evaluated",
            feedback=state.get("feedback", ""),
            payload={"passed": passed, "strategy": "self_report"},
        )
        self.long_term_memory.record_step_result(
            user_id=state.get("user_id", "default_user"),
            step=state["current_step"],
            passed=passed,
            skipped=False,
            session_id=state["session_id"],
            feedback=state.get("feedback", ""),
            metadata={"feedback_type": state.get("feedback_type", "")},
        )
        return {**state, "step_passed": passed}

    def debug_node(self, state: LearningGraphState) -> LearningGraphState:
        """Handle error feedback with DebugCoach."""
        tutor_response = self.debug_coach.troubleshoot(
            current_step=state["current_step"],
            retrieved_context=state.get("context", []),
            user_profile={},
            user_input=state.get("feedback", ""),
        )
        self.long_term_memory.record_debug_case(
            user_id=state.get("user_id", "default_user"),
            error_log=state.get("feedback", ""),
            resolved=False,
            session_id=state["session_id"],
            step_id=state["current_step_id"],
            step_title=state["current_step"]["title"],
            metadata={"feedback_type": state.get("feedback_type", "")},
        )
        self._record_tutor_event(state, "debug_tutor_output", tutor_response)
        return {
            **state,
            "response": self._format_tutor_response(tutor_response),
            "tutor_response": tutor_response.to_dict(),
            "step_passed": False,
        }

    def hint_node(self, state: LearningGraphState) -> LearningGraphState:
        """Handle implementation questions with CodeCoach."""
        tutor_response = self.code_coach.guide(
            current_step=state["current_step"],
            retrieved_context=state.get("context", []),
            user_profile={},
            user_input=state.get("feedback", ""),
        )
        self._record_tutor_event(state, "code_coach_output", tutor_response)
        return {
            **state,
            "response": self._format_tutor_response(tutor_response),
            "tutor_response": tutor_response.to_dict(),
            "step_passed": False,
        }

    def theory_node(self, state: LearningGraphState) -> LearningGraphState:
        """Handle conceptual confusion with TheoryTutor."""
        tutor_response = self.theory_tutor.explain(
            current_step=state["current_step"],
            retrieved_context=state.get("context", []),
            user_profile={},
            user_input=state.get("feedback", ""),
        )
        self._record_tutor_event(state, "theory_tutor_output", tutor_response)
        return {
            **state,
            "response": self._format_tutor_response(tutor_response),
            "tutor_response": tutor_response.to_dict(),
            "step_passed": False,
        }

    def step_guard_node(self, state: LearningGraphState) -> LearningGraphState:
        """Block advancing unless the current step passed."""
        can_advance = bool(state.get("step_passed"))
        response = (
            "当前步骤已通过，可以进入下一步。"
            if can_advance
            else "当前步骤尚未通过，暂时不能跳过或进入下一步。"
        )
        self._add_event_from_state(
            state,
            event_type="step_guard_checked",
            feedback=state.get("feedback", ""),
            payload={"can_advance": can_advance},
        )
        if state.get("feedback_type") == "skip_request":
            self.long_term_memory.record_step_result(
                user_id=state.get("user_id", "default_user"),
                step=state["current_step"],
                passed=False,
                skipped=True,
                session_id=state["session_id"],
                feedback=state.get("feedback", ""),
                metadata={"feedback_type": state.get("feedback_type", "")},
            )
        return {**state, "can_advance": can_advance, "response": response}

    def advance_step_node(self, state: LearningGraphState) -> LearningGraphState:
        """Advance to the next step after guard approval."""
        route_id = state["route_id"]
        steps = self.route_repository.list_steps(route_id)
        current_index = int(state["current_step_index"])
        next_index = min(current_index + 1, len(steps) - 1)
        next_step = steps[next_index]
        status = "COMPLETED" if next_index == current_index else "ACTIVE"
        self.session_repository.save_session(
            session_id=state["session_id"],
            user_goal=state["user_goal"],
            route_id=route_id,
            current_step_index=next_index,
            current_step_id=next_step.id,
            status=status,
            state={"last_feedback_type": state.get("feedback_type", "")},
            user_id=state.get("user_id", "default_user"),
        )
        self._add_event(
            session_id=state["session_id"],
            route_id=route_id,
            step_id=next_step.id,
            event_type="step_advanced",
            payload={"current_step_index": next_index},
        )
        next_step_dict = self._active_step_to_dict(next_step)
        response = "已完成所有步骤，进入面试模式。"
        if status != "COMPLETED":
            response = (
                f"已进入下一步：{next_step.title}\n"
                f"{self._format_step_presentation(next_step_dict)}"
            )
        return {
            **state,
            "current_step_index": next_index,
            "current_step_id": next_step.id,
            "current_step": next_step_dict,
            "status": status,
            "response": response,
        }

    def update_memory_node(self, state: LearningGraphState) -> LearningGraphState:
        """Persist lightweight session memory after a transition."""
        self.session_repository.save_session(
            session_id=state["session_id"],
            user_goal=state["user_goal"],
            route_id=state["route_id"],
            current_step_index=int(state["current_step_index"]),
            current_step_id=state["current_step_id"],
            status=state.get("status", "ACTIVE"),
            state={
                "feedback_type": state.get("feedback_type", ""),
                "step_passed": bool(state.get("step_passed")),
            },
            user_id=state.get("user_id", "default_user"),
        )
        self._add_event_from_state(state, event_type="memory_updated")
        return state

    def end_node(self, state: LearningGraphState) -> LearningGraphState:
        """End the current graph turn."""
        self._add_event_from_state(state, event_type="turn_ended")
        return state

    def classify_feedback(
        self,
        feedback: str,
        current_step: dict[str, Any] | None = None,
    ) -> FeedbackType:
        """Classify feedback with deterministic MVP rules."""
        normalized = feedback.lower()
        if self._looks_like_acceptance_answer(normalized):
            return "done"
        if any(marker in normalized for marker in ["完成", "做完", "通过"]):
            return "done"
        if any(marker in normalized for marker in ["报错", "error", "traceback", "exception"]):
            return "error"
        if any(marker in normalized for marker in ["跳过", "skip"]):
            return "skip_request"

        if current_step and self._is_development_step(current_step):
            return "stuck"

        operation_markers = [
            "卡住",
            "不会",
            "不知道",
            "怎么做",
            "怎么写",
            "怎么定义",
            "写什么",
            "哪些文件",
            "什么文件",
            "该干什么",
            "干什么",
            "要做什么",
            "我要做什么",
            "需要知道我要做什么",
            "下一步",
            "接下来",
            "如何实现",
        ]
        if any(marker in normalized for marker in operation_markers):
            return "stuck"
        concept_markers = ["不理解", "没懂", "为什么", "是什么", "什么意思", "区别"]
        if any(marker in normalized for marker in concept_markers):
            return "confused"
        return "unknown"

    def _is_development_step(self, current_step: dict[str, Any]) -> bool:
        title = str(current_step.get("title", ""))
        concept_only_titles = {"理解 Agent 最小执行循环", "总结并进入面试模式"}
        return title not in concept_only_titles

    def _looks_like_acceptance_answer(self, normalized_feedback: str) -> bool:
        """Treat a complete ReAct loop explanation as passing the concept step."""
        required_terms = ["thought", "action", "observation"]
        has_loop_terms = all(term in normalized_feedback for term in required_terms)
        has_final = "final answer" in normalized_feedback or "最终答案" in normalized_feedback
        return has_loop_terms and has_final

    def _step_to_dict(self, step: Any) -> dict[str, Any]:
        return {
            "id": step.id,
            "title": step.title,
            "status": step.status,
            "theory_points": json.loads(step.theory_points_json),
            "acceptance_criteria": json.loads(step.acceptance_criteria_json),
            "common_mistakes": json.loads(step.common_mistakes_json),
            "related_sources": json.loads(step.related_sources_json),
            "metadata": json.loads(step.metadata_json),
        }

    def _active_step_to_dict(self, step: Any) -> dict[str, Any]:
        step_dict = self._step_to_dict(step)
        if step_dict["status"] == "LOCKED":
            step_dict["status"] = "READY"
        return step_dict

    def _planned_step_to_dict(self, step: Any) -> dict[str, Any]:
        return {
            "id": step.id,
            "title": step.title,
            "status": step.status,
            "theory_points": step.theory_points,
            "acceptance_criteria": step.acceptance_criteria,
            "common_mistakes": step.common_mistakes,
            "related_sources": step.related_sources,
            "metadata": step.metadata,
        }

    def _record_tutor_event(
        self,
        state: LearningGraphState,
        event_type: str,
        tutor_response: TutorResponse,
    ) -> None:
        self._add_event_from_state(
            state,
            event_type=event_type,
            feedback=state.get("feedback", ""),
            payload={"tutor_response": tutor_response.to_dict()},
        )

    def _format_tutor_response(self, tutor_response: TutorResponse) -> str:
        mode_label = tutor_response.metadata.get("mode_label")
        lines = [f"类型：{mode_label}" if mode_label else "", tutor_response.summary]
        lines = [line for line in lines if line]
        if tutor_response.guidance:
            lines.append("操作步骤：")
            lines.extend(f"- {item}" for item in tutor_response.guidance)
        if tutor_response.hints:
            lines.append("提示：")
            lines.extend(f"- {item}" for item in tutor_response.hints)
        if tutor_response.next_action:
            lines.append(f"下一步：{tutor_response.next_action}")
        return "\n".join(lines)

    def _format_step_presentation(self, step: dict[str, Any]) -> str:
        action_hint = step.get("metadata", {}).get("action_hint", "")
        lines = [
            f"当前步骤：{step['title']}",
            f"状态：{step['status']}",
        ]
        if action_hint:
            lines.append(f"你现在要做：{action_hint}")
        criteria = [str(item) for item in step["acceptance_criteria"]]
        if len(criteria) == 1:
            lines.append(f"验收标准：{criteria[0]}")
        else:
            lines.append("验收标准：")
            lines.extend(f"- {item}" for item in criteria)
        return "\n".join(lines)

    def _add_event_from_state(
        self,
        state: LearningGraphState,
        event_type: str,
        feedback: str = "",
        payload: dict[str, object] | None = None,
    ) -> None:
        self._add_event(
            session_id=state["session_id"],
            route_id=state["route_id"],
            step_id=state["current_step_id"],
            event_type=event_type,
            feedback=feedback,
            payload=payload,
        )

    def _add_event(
        self,
        session_id: str,
        route_id: str,
        step_id: str,
        event_type: str,
        feedback: str = "",
        payload: dict[str, object] | None = None,
    ) -> None:
        self.session_repository.add_event(
            event_id=f"event_{uuid.uuid4().hex}",
            session_id=session_id,
            route_id=route_id,
            step_id=step_id,
            event_type=event_type,
            feedback=feedback,
            payload=payload,
        )
