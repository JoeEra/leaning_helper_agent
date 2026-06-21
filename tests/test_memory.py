from fastapi.testclient import TestClient
from sqlmodel import create_engine

from devmentor.main import app
from devmentor.memory.long_term import LongTermMemory
from devmentor.memory.short_term import ShortTermMemory
from devmentor.rag.embeddings import HashEmbedding
from devmentor.rag.vector_store import ChromaVectorStore

STEP = {
    "id": "step_react_loop",
    "title": "理解 ReAct Agent 最小执行循环",
    "metadata": {"route": "react_minimal_agent"},
}


def build_memory(tmp_path) -> LongTermMemory:
    engine = create_engine(f"sqlite:///{tmp_path / 'memory.db'}")
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    return LongTermMemory(
        engine=engine,
        vector_store=vector_store,
        embedding_provider=HashEmbedding(),
    )


def test_step_pass_updates_profile_and_user_memory(tmp_path) -> None:
    memory = build_memory(tmp_path)

    profile = memory.record_step_result(
        user_id="user_1",
        step=STEP,
        passed=True,
        session_id="session_1",
        feedback="我完成了",
    )

    assert profile.react == 0.05
    assert profile.project_expression == 0.05
    assert memory.vector_store is not None
    assert memory.vector_store.count("user_memory") == 1

    results = ShortTermMemory(engine=memory.engine).list_step_results("user_1")
    assert len(results) == 1
    assert results[0].passed is True


def test_step_failure_and_skip_update_profile(tmp_path) -> None:
    memory = build_memory(tmp_path)
    memory.record_step_result(user_id="user_1", step=STEP, passed=True)

    failed_profile = memory.record_step_result(user_id="user_1", step=STEP, passed=False)
    skipped_profile = memory.record_step_result(
        user_id="user_1",
        step=STEP,
        passed=False,
        skipped=True,
    )

    assert failed_profile.react == 0.02
    assert skipped_profile.react == 0.02
    assert skipped_profile.confidence["react"] == 0.9


def test_debug_case_history_and_resolved_profile_update(tmp_path) -> None:
    memory = build_memory(tmp_path)

    profile = memory.record_debug_case(
        user_id="user_1",
        error_log="Traceback ... ValueError: invalid action",
        resolved=True,
        session_id="session_1",
        step_id=STEP["id"],
        step_title=STEP["title"],
        resolution_notes="Fixed action parser",
    )

    assert profile.debugging == 0.04
    cases = ShortTermMemory(engine=memory.engine).list_debug_cases("user_1")
    assert len(cases) == 1
    assert cases[0].resolved is True
    assert "ValueError" in cases[0].error_log


def test_interview_score_updates_profile_and_weak_topics(tmp_path) -> None:
    memory = build_memory(tmp_path)

    high_profile = memory.record_interview_score(
        user_id="user_1",
        question_id="q1",
        score=85,
        category="RAG",
        skills=["rag"],
    )
    low_profile = memory.record_interview_score(
        user_id="user_1",
        question_id="q2",
        score=50,
        category="Memory",
        skills=["memory"],
        weak_topics=["Memory RAG"],
    )

    assert high_profile.rag == 0.05
    assert low_profile.memory == 0.0
    assert "Memory RAG" in low_profile.weak_topics
    assert memory.weak_topics_for_interview("user_1") == ["Memory RAG"]

    scores = ShortTermMemory(engine=memory.engine).list_interview_scores("user_1")
    assert len(scores) == 2


def test_profile_endpoint_returns_user_profile() -> None:
    client = TestClient(app)

    response = client.get("/profile/api_user")

    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == "api_user"
    assert "react" in data
    assert "weak_topics" in data
