from typer.testing import CliRunner

from devmentor.cli.app import app


def test_cli_help() -> None:
    runner = CliRunner()

    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "Devmentor developer and operations CLI" in result.output


def test_cli_version() -> None:
    runner = CliRunner()

    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert "0.1.0" in result.output


def test_cli_workflow_commands_use_saved_state(monkeypatch) -> None:
    runner = CliRunner()

    class FakeScanResult:
        repo_id = "hello-agents"
        local_path = "data/repos/hello-agents"
        markdown_files = ["README.md"]
        code_files = []
        interview_files = []
        answer_files = []
        faq_files = []

    def fake_load_repo(self, source: str, reuse_existing: bool = True):
        return FakeScanResult()

    def fake_plan(self, goal: str, repo_id: str = ""):
        return {"id": "route_1", "tasks": [{"steps": [1, 2]}]}

    def fake_start_session(self, goal=None, route_id=None, user_id="default_user"):
        return {
            "session_id": "session_1",
            "route_id": route_id or "route_1",
            "user_goal": goal or "学习 ReAct 并实现最小 Agent",
            "response": "当前步骤：理解 Agent 最小执行循环",
        }

    def fake_feedback(self, session_id: str, feedback: str, error_log: str = ""):
        return {
            "session_id": session_id,
            "current_step_id": "step_1",
            "current_step_index": 1,
            "response": "已进入下一步",
        }

    monkeypatch.setattr("devmentor.services.workflow.WorkflowService.load_repo", fake_load_repo)
    monkeypatch.setattr("devmentor.services.workflow.WorkflowService.plan", fake_plan)
    monkeypatch.setattr(
        "devmentor.services.workflow.WorkflowService.start_session",
        fake_start_session,
    )
    monkeypatch.setattr(
        "devmentor.services.workflow.WorkflowService.handle_feedback",
        fake_feedback,
    )

    with runner.isolated_filesystem():
        load_result = runner.invoke(app, ["load", "hello-agents"])
        plan_result = runner.invoke(
            app,
            ["plan", "--repo-id", "hello-agents", "--goal", "学习 ReAct 并实现最小 Agent"],
        )
        start_result = runner.invoke(app, ["start", "--route-id", "route_1"])
        feedback_result = runner.invoke(app, ["feedback", "我完成了"])

    assert load_result.exit_code == 0
    assert "hello-agents" in load_result.output
    assert plan_result.exit_code == 0
    assert "route_1" in plan_result.output
    assert start_result.exit_code == 0
    assert "session_1" in start_result.output
    assert feedback_result.exit_code == 0
    assert "已进入下一步" in feedback_result.output


def test_cli_interview_commands_use_saved_state(monkeypatch) -> None:
    runner = CliRunner()

    def fake_next_question(self, user_id: str, repo_id: str, learned_topics=None):
        return {
            "id": "question_record_1",
            "repo_id": repo_id,
            "question_id": "4.1",
            "category": "Agent",
            "question_text": "How does ReAct work?",
        }

    def fake_answer(self, user_id: str, question_record_id: str, answer: str):
        return {
            "evaluation": {
                "score": 82,
                "missing_points": ["trace"],
                "improved_answer": "Add trace and tests.",
                "follow_up_questions": ["How would you test it?"],
            }
        }

    monkeypatch.setattr(
        "devmentor.services.workflow.WorkflowService.next_interview_question",
        fake_next_question,
    )
    monkeypatch.setattr(
        "devmentor.services.workflow.WorkflowService.answer_interview_question",
        fake_answer,
    )

    with runner.isolated_filesystem():
        start_result = runner.invoke(app, ["interview", "start"])
        answer_result = runner.invoke(app, ["interview", "answer", "ReAct uses a loop."])

    assert start_result.exit_code == 0
    assert "How does ReAct work?" in start_result.output
    assert answer_result.exit_code == 0
    assert "82" in answer_result.output
