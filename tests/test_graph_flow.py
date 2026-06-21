import json

from sqlmodel import create_engine

from devmentor.agents.graph import LearningGraph
from devmentor.db.repositories import LearningSessionRepository

GOAL = "学习 ReAct 并实现最小 Agent"


def test_start_session_returns_first_step(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)

    state = graph.start_session(GOAL)

    assert state["session_id"].startswith("session_")
    assert state["current_step_index"] == 0
    assert state["current_step"]["status"] == "READY"
    assert "当前步骤" in state["response"]
    assert "你现在要做" in state["response"]

    session = LearningSessionRepository(engine=engine).get_session(state["session_id"])
    assert session is not None
    assert session.current_step_index == 0


def test_done_feedback_advances_to_next_step(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)

    next_state = graph.handle_feedback(start_state["session_id"], "我完成了")

    assert next_state["feedback_type"] == "done"
    assert next_state["step_passed"] is True
    assert next_state["can_advance"] is True
    assert next_state["current_step_index"] == 1
    assert "已进入下一步" in next_state["response"]
    assert next_state["current_step"]["status"] == "READY"
    assert "第一步，我们先创建文件" in next_state["response"]
    assert "验收标准：创建可运行的示例包结构。; pytest 能发现测试文件。" not in next_state[
        "response"
    ]
    assert "验收标准：\n- 创建可运行的示例包结构。\n- pytest 能发现测试文件。" in next_state[
        "response"
    ]


def test_react_loop_explanation_can_pass_first_step(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)

    state = graph.handle_feedback(
        start_state["session_id"],
        (
            "大脑 LLM 感知环境状态，进行 Thought，做出自主决策，调用 tool 进行 Action，"
            "再对效果进行 Observation，符合要求后输出 Final Answer"
        ),
    )

    assert state["feedback_type"] == "done"
    assert state["current_step_index"] == 1
    assert state["current_step"]["title"] == "创建示例项目结构"
    assert "第一步，我们先创建文件" in state["response"]


def test_error_feedback_routes_to_debug_node_without_advancing(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)

    state = graph.handle_feedback(
        start_state["session_id"],
        "我报错了 traceback ValueError: bad action",
    )

    assert state["feedback_type"] == "error"
    assert state["current_step_index"] == 0
    assert state["tutor_response"]["kind"] == "debug_plan"
    assert state["tutor_response"]["step_id"] == state["current_step_id"]
    assert "ValueError" in state["response"]


def test_concept_step_confusion_routes_to_theory_node(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)

    state = graph.handle_feedback(start_state["session_id"], "我不理解 ReAct 为什么要这样做")

    assert state["feedback_type"] == "confused"
    assert state["current_step_index"] == 0
    assert state["tutor_response"]["kind"] == "theory"
    assert state["tutor_response"]["step_id"] == state["current_step_id"]
    assert "ReAct" in state["response"]


def test_development_step_confusion_routes_to_code_coach(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)
    project_state = graph.handle_feedback(start_state["session_id"], "我完成了")
    tool_state = graph.handle_feedback(project_state["session_id"], "我完成了")

    state = graph.handle_feedback(tool_state["session_id"], "我不理解，怎么定义")

    assert state["feedback_type"] == "stuck"
    assert state["current_step"]["title"] == "实现 Tool 抽象"
    assert state["tutor_response"]["kind"] == "code_hint"
    assert "类型：编码操作" in state["response"]
    assert "class BaseTool" in state["response"]
    assert "NotImplementedError" in state["response"]


def test_project_structure_file_question_gives_file_checklist(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)
    project_state = graph.handle_feedback(start_state["session_id"], "我完成了")

    state = graph.handle_feedback(project_state["session_id"], "这一步要写哪些文件")

    assert state["feedback_type"] == "stuck"
    assert state["current_step"]["title"] == "创建示例项目结构"
    assert state["tutor_response"]["kind"] == "code_hint"
    assert "react_agent_demo/agent.py" in state["response"]
    assert "react_agent_demo/tools.py" in state["response"]
    assert "tests/test_agent_demo.py" in state["response"]


def test_natural_next_action_question_routes_to_code_coach(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)
    project_state = graph.handle_feedback(start_state["session_id"], "我完成了")

    state = graph.handle_feedback(project_state["session_id"], "我要干什么接下来？")

    assert state["feedback_type"] == "stuck"
    assert "类型：编码操作" in state["response"]
    assert "react_agent_demo/agent.py" in state["response"]


def test_skip_feedback_routes_to_guard_and_cannot_advance(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)

    state = graph.handle_feedback(start_state["session_id"], "我想跳过")

    assert state["feedback_type"] == "skip_request"
    assert state["can_advance"] is False
    assert state["current_step_index"] == 0
    assert "不能跳过" in state["response"]


def test_tutor_outputs_are_saved_as_step_events(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)
    graph.handle_feedback(start_state["session_id"], "我不理解 ReAct")

    events = LearningSessionRepository(engine=engine).list_events(start_state["session_id"])
    tutor_events = [event for event in events if event.event_type == "theory_tutor_output"]

    assert tutor_events
    payload = json.loads(tutor_events[-1].payload_json)
    assert payload["tutor_response"]["kind"] == "theory"
    assert payload["tutor_response"]["step_id"] == start_state["current_step_id"]


def test_step_events_are_saved(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'graph.db'}")
    graph = LearningGraph(engine=engine)
    start_state = graph.start_session(GOAL)
    graph.handle_feedback(start_state["session_id"], "我完成了")

    events = LearningSessionRepository(engine=engine).list_events(start_state["session_id"])
    event_types = {event.event_type for event in events}

    assert "session_started" in event_types
    assert "feedback_classified" in event_types
    assert "step_evaluated" in event_types
    assert "step_advanced" in event_types
