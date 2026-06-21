import json

from sqlmodel import create_engine

from devmentor.db.repositories import LearningRouteRepository
from devmentor.planner.course_planner import LearningRoutePlanner


def test_learning_route_planner_creates_react_route_and_persists_it(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'planner.db'}")
    planner = LearningRoutePlanner(engine=engine)

    route = planner.plan("学习 ReAct 并实现最小 Agent")

    assert route.title == "学习 ReAct 并实现最小 Agent"
    assert route.status == "READY"
    assert len(route.tasks) >= 1

    task = route.tasks[0]
    assert task.status == "READY"
    assert task.title == "实现最小 ReAct Agent"
    assert len(task.steps) >= 12
    assert task.steps[0].title == "理解 Agent 最小执行循环"
    assert task.steps[0].status == "READY"
    assert all(step.status == "LOCKED" for step in task.steps[1:])
    assert all(step.acceptance_criteria for step in task.steps)
    assert all(step.theory_points for step in task.steps)
    assert all(step.common_mistakes for step in task.steps)
    assert all(step.related_sources for step in task.steps)
    assert all(step.metadata.get("action_hint") for step in task.steps)

    repository = LearningRouteRepository(engine=engine)
    route_record = repository.get_route(route.id)
    task_records = repository.list_tasks(route.id)
    step_records = repository.list_steps(route.id)

    assert route_record is not None
    assert route_record.user_goal == "学习 ReAct 并实现最小 Agent"
    assert len(task_records) == len(route.tasks)
    assert len(step_records) == len(task.steps)
    assert step_records[0].status == "READY"
    assert all(record.status == "LOCKED" for record in step_records[1:])
    assert json.loads(step_records[0].acceptance_criteria_json)
    assert json.loads(step_records[1].metadata_json)["action_hint"].startswith("第一步")
