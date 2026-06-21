"""Course-level learning route planner."""

import hashlib
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy.engine import Engine

from devmentor.db.repositories import LearningRouteRepository
from devmentor.planner.task_planner import LearningTask, TaskPlanner

RouteStatus = Literal["READY", "LOCKED", "DONE"]


@dataclass(frozen=True)
class LearningRoute:
    """A planned learning route."""

    id: str
    user_goal: str
    title: str
    description: str
    status: RouteStatus
    tasks: list[LearningTask]
    metadata: dict[str, object] = field(default_factory=dict)


class LearningRoutePlanner:
    """Generate and persist built-in learning routes."""

    BUILTIN_REACT_GOAL = "学习 ReAct 并实现最小 Agent"

    def __init__(
        self,
        task_planner: TaskPlanner | None = None,
        engine: Engine | None = None,
    ) -> None:
        self.task_planner = task_planner or TaskPlanner()
        self.repository = LearningRouteRepository(engine=engine)

    def plan(self, user_goal: str, save: bool = True) -> LearningRoute:
        """Plan a learning route from a user goal."""
        if not self._is_react_goal(user_goal):
            raise ValueError(f"No built-in route is available for goal: {user_goal}")

        route_id = self._route_id(user_goal)
        tasks = self.task_planner.plan_react_agent_tasks(route_id=route_id)
        route = LearningRoute(
            id=route_id,
            user_goal=user_goal,
            title=self.BUILTIN_REACT_GOAL,
            description=(
                "通过 12 个可验收步骤，理解 ReAct 思想并实现一个最小可测试 Agent。"
            ),
            status="READY",
            tasks=tasks,
            metadata={"route": "react_minimal_agent", "version": 2},
        )
        if save:
            self.repository.replace_route(route)
        return route

    def _is_react_goal(self, user_goal: str) -> bool:
        normalized = user_goal.lower().replace(" ", "")
        return "react" in normalized and "agent" in normalized

    def _route_id(self, user_goal: str) -> str:
        raw_value = f"route|{user_goal.strip().lower()}"
        digest = hashlib.sha256(raw_value.encode("utf-8")).hexdigest()[:16]
        return f"route_{digest}"
