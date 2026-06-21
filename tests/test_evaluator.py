from pathlib import Path

from sqlmodel import create_engine

from devmentor.interview.evaluator import AnswerEvaluator
from devmentor.interview.interviewer import InterviewAgent
from devmentor.interview.question_parser import InterviewParser
from devmentor.memory.long_term import LongTermMemory
from devmentor.memory.short_term import ShortTermMemory
from devmentor.rag.embeddings import HashEmbedding
from devmentor.rag.vector_store import ChromaVectorStore


class FakeLLM:
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, prompt: str, variables: dict[str, object]) -> str:
        self.calls += 1
        return "LLM feedback: structure is clear, but add one implementation tradeoff."


REFERENCE_ANSWER = (
    "ReAct is an agent pattern that alternates Thought, Action, Observation and Final Answer. "
    "The agent reasons about the next step, calls tools, observes tool results, keeps state or "
    "trace, and stops when the answer is ready or max_iterations is reached."
)


def test_evaluator_scores_answer_and_outputs_feedback() -> None:
    evaluator = AnswerEvaluator()

    result = evaluator.evaluate(
        question_id="4.1",
        question_text="How does ReAct work?",
        reference_answer=REFERENCE_ANSWER,
        user_answer=(
            "ReAct uses Thought, Action and Observation in a loop. In my project I would "
            "implement an AgentState, a Tool interface, trace records, max_iterations, "
            "and pytest cases for tool errors."
        ),
        category="Agent",
    )

    assert 0 <= result.score <= 100
    assert result.score >= 70
    assert result.dimensions.concept_accuracy > 0
    assert result.reference_answer == REFERENCE_ANSWER
    assert result.improvement_suggestions
    assert result.improved_answer
    assert result.follow_up_questions


def test_evaluator_penalizes_missing_and_wrong_answer() -> None:
    evaluator = AnswerEvaluator()

    result = evaluator.evaluate(
        question_id="4.1",
        question_text="How does ReAct work?",
        reference_answer=REFERENCE_ANSWER,
        user_answer="ReAct does not need tools. Agent has no state and only calls once.",
        category="Agent",
    )

    assert result.score < 60
    assert result.missing_points
    assert result.obvious_errors
    assert any("明显错误" in item for item in result.improvement_suggestions)


def test_evaluator_accepts_fake_llm() -> None:
    fake_llm = FakeLLM()
    evaluator = AnswerEvaluator(llm=fake_llm)

    result = evaluator.evaluate(
        question_id="4.1",
        question_text="How does ReAct work?",
        reference_answer=REFERENCE_ANSWER,
        user_answer="ReAct alternates Thought, Action and Observation.",
        category="Agent",
    )

    assert fake_llm.calls == 1
    assert result.llm_feedback.startswith("LLM feedback")
    assert result.metadata["strategy"] == "rules_with_optional_llm"


def test_interview_agent_selects_hello_agents_question_and_updates_profile(tmp_path: Path) -> None:
    repo_root = Path("hello-agents")
    engine = create_engine(f"sqlite:///{tmp_path / 'interview_agent.db'}")
    vector_store = ChromaVectorStore(persist_directory=tmp_path / "chroma")
    embedding = HashEmbedding()
    parser = InterviewParser(
        engine=engine,
        vector_store=vector_store,
        embedding_provider=embedding,
    )
    parser.parse_save_and_index(
        repo_root / "Extra-Chapter",
        repo_id="hello-agents",
        repo_root=repo_root,
    )
    memory = LongTermMemory(
        engine=engine,
        vector_store=vector_store,
        embedding_provider=embedding,
    )
    memory.record_interview_score(
        user_id="user_1",
        question_id="seed",
        score=50,
        category="Agent",
        skills=["react"],
        weak_topics=["Agent"],
    )
    agent = InterviewAgent(engine=engine, memory=memory, evaluator=AnswerEvaluator())

    question = agent.next_question(
        user_id="user_1",
        repo_id="hello-agents",
        learned_topics=["ReAct", "Agent"],
    )
    result = agent.evaluate_answer(
        user_id="user_1",
        question_record_id=question.id,
        user_answer=(
            "Agent uses reasoning, tools and observations. In my project I would implement "
            "AgentState, Tool, trace, max_iterations and pytest coverage."
        ),
    )

    assert question.repo_id == "hello-agents"
    assert question.question_text
    assert result.evaluation.score >= 0
    assert result.evaluation.improvement_suggestions
    assert result.profile["user_id"] == "user_1"

    scores = ShortTermMemory(engine=engine).list_interview_scores("user_1")
    assert len(scores) >= 2
