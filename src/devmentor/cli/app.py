"""Command line interface for Devmentor."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table

from devmentor import __version__
from devmentor.core.config import Settings, get_settings
from devmentor.services.workflow import WorkflowService

STATE_FILE = Path(".devmentor_state.json")

app = typer.Typer(
    name="devmentor",
    help="Devmentor developer and operations CLI.",
    no_args_is_help=True,
)
interview_app = typer.Typer(help="Interview practice commands.", no_args_is_help=True)
app.add_typer(interview_app, name="interview")
console = Console()


def version_callback(value: bool) -> None:
    """Print the package version and exit."""
    if value:
        console.print(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=version_callback, help="Show the version and exit."),
    ] = False,
) -> None:
    """Devmentor command group."""


@app.command()
def config() -> None:
    """Show non-secret runtime configuration."""
    settings: Settings = get_settings()
    console.print(
        {
            "app_name": settings.app_name,
            "app_env": settings.app_env,
            "app_debug": settings.app_debug,
            "app_host": settings.app_host,
            "app_port": settings.app_port,
            "database_url": settings.database_url,
            "chroma_persist_directory": settings.chroma_persist_directory,
        }
    )


@app.command()
def load(
    source: Annotated[str, typer.Argument(help="GitHub URL or local repository path.")],
    no_reuse: Annotated[
        bool,
        typer.Option("--no-reuse", help="Fail if a GitHub clone directory already exists."),
    ] = False,
) -> None:
    """Load and scan a learning repository."""
    result = WorkflowService().load_repo(source=source, reuse_existing=not no_reuse)
    state = _load_state()
    state["repo_id"] = result.repo_id
    state["local_path"] = result.local_path
    _save_state(state)
    console.print(f"已加载仓库：[bold]{result.repo_id}[/bold]")
    console.print(f"本地路径：{result.local_path}")
    console.print(
        {
            "markdown": len(result.markdown_files),
            "code": len(result.code_files),
            "interview": len(result.interview_files),
            "answers": len(result.answer_files),
            "faq": len(result.faq_files),
        }
    )


@app.command()
def index(
    repo_id: Annotated[
        str | None,
        typer.Option("--repo-id", help="Repository id returned by `devmentor load`."),
    ] = None,
) -> None:
    """Parse and index a loaded repository."""
    state = _load_state()
    resolved_repo_id = repo_id or state.get("repo_id")
    if not resolved_repo_id:
        _fail("Missing repo id. Run `devmentor load ...` or pass `--repo-id`.")
    result = WorkflowService().index_repo(repo_id=str(resolved_repo_id))
    state["repo_id"] = result["repo_id"]
    _save_state(state)
    console.print(f"已索引仓库：[bold]{result['repo_id']}[/bold]")
    console.print(result)


@app.command()
def plan(
    goal: Annotated[str, typer.Option("--goal", help="Learning goal.")],
    repo_id: Annotated[str | None, typer.Option("--repo-id", help="Repository id.")] = None,
) -> None:
    """Create a learning route."""
    state = _load_state()
    resolved_repo_id = repo_id or state.get("repo_id", "")
    result = WorkflowService().plan(goal=goal, repo_id=str(resolved_repo_id))
    state["repo_id"] = resolved_repo_id
    state["route_id"] = result["id"]
    state["goal"] = goal
    _save_state(state)
    console.print(f"学习路线：[bold]{result['id']}[/bold]")
    console.print(f"任务数：{len(result['tasks'])}")
    console.print(f"步骤数：{sum(len(task['steps']) for task in result['tasks'])}")


@app.command()
def start(
    route_id: Annotated[
        str | None,
        typer.Option("--route-id", help="Route id returned by `devmentor plan`."),
    ] = None,
    goal: Annotated[str | None, typer.Option("--goal", help="Start directly from a goal.")] = None,
    user_id: Annotated[
        str,
        typer.Option("--user-id", help="User id for profile memory."),
    ] = "local",
) -> None:
    """Start a controlled learning session."""
    state = _load_state()
    resolved_route_id = route_id or state.get("route_id")
    resolved_goal = goal or state.get("goal")
    result = WorkflowService().start_session(
        goal=str(resolved_goal) if resolved_goal else None,
        route_id=str(resolved_route_id) if resolved_route_id else None,
        user_id=user_id,
    )
    state.update(
        {
            "session_id": result["session_id"],
            "route_id": result["route_id"],
            "user_id": user_id,
            "goal": result["user_goal"],
        }
    )
    _save_state(state)
    console.print(f"学习会话：[bold]{result['session_id']}[/bold]")
    console.print(result["response"])


@app.command()
def feedback(
    text: Annotated[str, typer.Argument(help="Feedback for the current step.")],
    session_id: Annotated[
        str | None,
        typer.Option("--session-id", help="Session id. Defaults to saved CLI session."),
    ] = None,
    error_log: Annotated[
        Path | None,
        typer.Option("--error-log", help="Path to an error log file."),
    ] = None,
) -> None:
    """Submit feedback for the current step."""
    state = _load_state()
    resolved_session_id = session_id or state.get("session_id")
    if not resolved_session_id:
        _fail("Missing session id. Run `devmentor start` first or pass `--session-id`.")
    log_text = error_log.read_text(encoding="utf-8") if error_log else ""
    result = WorkflowService().handle_feedback(
        session_id=str(resolved_session_id),
        feedback=text,
        error_log=log_text,
    )
    state["session_id"] = result["session_id"]
    state["current_step_id"] = result["current_step_id"]
    state["current_step_index"] = result["current_step_index"]
    _save_state(state)
    console.print(result["response"])


@app.command()
def profile(
    user_id: Annotated[str | None, typer.Argument(help="User id.")] = None,
) -> None:
    """Show a user skill profile."""
    from devmentor.memory.long_term import LongTermMemory

    state = _load_state()
    resolved_user_id = user_id or state.get("user_id", "local")
    profile_data = LongTermMemory().get_profile(str(resolved_user_id)).to_dict()
    table = Table(title=f"Profile: {resolved_user_id}")
    table.add_column("Skill")
    table.add_column("Score")
    for skill in [
        "react",
        "tool_calling",
        "rag",
        "memory",
        "debugging",
        "testing",
        "project_expression",
        "interview_expression",
    ]:
        table.add_row(skill, str(profile_data[skill]))
    console.print(table)
    console.print({"weak_topics": profile_data["weak_topics"]})


@interview_app.command("start")
def interview_start(
    user_id: Annotated[
        str | None,
        typer.Option("--user-id", help="User id. Defaults to saved CLI user."),
    ] = None,
    repo_id: Annotated[
        str | None,
        typer.Option("--repo-id", help="Repository id. Defaults to saved CLI repo."),
    ] = None,
) -> None:
    """Ask the next interview question."""
    state = _load_state()
    resolved_user_id = user_id or state.get("user_id", "local")
    resolved_repo_id = repo_id or state.get("repo_id", "hello-agents")
    result = WorkflowService().next_interview_question(
        user_id=str(resolved_user_id),
        repo_id=str(resolved_repo_id),
        learned_topics=["ReAct", "Agent"],
    )
    state["user_id"] = resolved_user_id
    state["repo_id"] = result["repo_id"]
    state["question_record_id"] = result["id"]
    _save_state(state)
    console.print(f"面试题 [{result['question_id']} {result['category']}]：")
    console.print(result["question_text"])


@interview_app.command("answer")
def interview_answer(
    answer: Annotated[str, typer.Argument(help="Your interview answer.")],
    user_id: Annotated[
        str | None,
        typer.Option("--user-id", help="User id. Defaults to saved CLI user."),
    ] = None,
    question_id: Annotated[
        str | None,
        typer.Option("--question-id", help="Question record id. Defaults to saved question."),
    ] = None,
) -> None:
    """Submit and score an interview answer."""
    state = _load_state()
    resolved_user_id = user_id or state.get("user_id", "local")
    resolved_question_id = question_id or state.get("question_record_id")
    if not resolved_question_id:
        _fail("Missing question id. Run `devmentor interview start` first.")
    result = WorkflowService().answer_interview_question(
        user_id=str(resolved_user_id),
        question_record_id=str(resolved_question_id),
        answer=answer,
    )
    evaluation = result["evaluation"]
    console.print(f"得分：[bold]{evaluation['score']}[/bold]/100")
    console.print("缺失点：")
    console.print(evaluation["missing_points"])
    console.print("改进答案：")
    console.print(evaluation["improved_answer"])
    console.print("追问：")
    console.print(evaluation["follow_up_questions"])


def _load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save_state(state: dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _fail(message: str) -> None:
    console.print(f"[red]{message}[/red]")
    raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
