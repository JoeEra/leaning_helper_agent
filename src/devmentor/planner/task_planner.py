"""Task planning for learning routes."""

import hashlib
from dataclasses import dataclass, field
from typing import Literal

from devmentor.planner.step_planner import LearningStep, StepPlanner

TaskStatus = Literal["READY", "LOCKED", "DONE"]


@dataclass(frozen=True)
class LearningTask:
    """A learning task containing ordered steps."""

    id: str
    title: str
    description: str
    status: TaskStatus
    steps: list[LearningStep]
    metadata: dict[str, object] = field(default_factory=dict)


class TaskPlanner:
    """Create built-in task plans."""

    def __init__(self, step_planner: StepPlanner | None = None) -> None:
        self.step_planner = step_planner or StepPlanner()

    def plan_react_agent_tasks(self, route_id: str) -> list[LearningTask]:
        """Return tasks for the ReAct minimal agent route."""
        title = "实现最小 ReAct Agent"
        task_id = self._task_id(route_id=route_id, title=title)
        steps = self.step_planner.plan_react_agent_steps(route_id=route_id, task_id=task_id)
        return [
            LearningTask(
                id=task_id,
                title=title,
                description=(
                    "从概念、项目结构、工具抽象到测试，完成一个可解释、可测试的最小 ReAct Agent。"
                ),
                status="READY",
                steps=steps,
                metadata={"route": "react_minimal_agent", "order": 1},
            )
        ]

    def _task_id(self, route_id: str, title: str) -> str:
        raw_value = f"{route_id}|{title}"
        return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()
