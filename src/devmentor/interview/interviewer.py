"""Interview agent for selecting questions and evaluating answers."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy.engine import Engine

from devmentor.db.repositories import InterviewQuestionRepository
from devmentor.db.schema import InterviewQuestionRecord
from devmentor.interview.evaluator import AnswerEvaluator, EvaluationResult, EvaluatorLLM
from devmentor.memory.long_term import LongTermMemory
from devmentor.memory.profile import normalize_skills
from devmentor.rag.embeddings import EmbeddingProvider
from devmentor.rag.vector_store import ChromaVectorStore


@dataclass(frozen=True)
class InterviewQuestionPrompt:
    """One interview question presented to the user."""

    id: str
    repo_id: str
    question_id: str
    category: str
    question_text: str
    tags: list[str] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly representation."""
        return asdict(self)


@dataclass(frozen=True)
class InterviewAnswerResult:
    """Result after evaluating a user's answer."""

    user_id: str
    question: InterviewQuestionPrompt
    evaluation: EvaluationResult
    profile: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly representation."""
        return {
            "user_id": self.user_id,
            "question": self.question.to_dict(),
            "evaluation": self.evaluation.to_dict(),
            "profile": self.profile,
        }


class InterviewAgent:
    """Select one question at a time and evaluate user answers."""

    def __init__(
        self,
        engine: Engine | None = None,
        memory: LongTermMemory | None = None,
        evaluator: AnswerEvaluator | None = None,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        llm: EvaluatorLLM | None = None,
    ) -> None:
        self.question_repository = InterviewQuestionRepository(engine=engine)
        self.memory = memory or LongTermMemory(
            engine=engine,
            vector_store=vector_store,
            embedding_provider=embedding_provider,
        )
        self.evaluator = evaluator or AnswerEvaluator(llm=llm)

    def next_question(
        self,
        user_id: str,
        repo_id: str = "hello-agents",
        learned_topics: list[str] | None = None,
    ) -> InterviewQuestionPrompt:
        """Select the next interview question for a user."""
        questions = self.question_repository.list_by_repo_id(repo_id)
        if not questions:
            questions = self.question_repository.list_all()
        if not questions:
            raise ValueError("No interview questions are available. Parse a repository first.")

        weak_topics = self.memory.weak_topics_for_interview(user_id)
        selected = self._select_question(
            questions=questions,
            weak_topics=weak_topics,
            learned_topics=learned_topics or [],
        )
        reason = self._selection_reason(selected, weak_topics, learned_topics or [])
        return self._to_prompt(selected, reason=reason)

    def evaluate_answer(
        self,
        user_id: str,
        question_record_id: str,
        user_answer: str,
    ) -> InterviewAnswerResult:
        """Evaluate an answer, persist the score, and update long-term memory."""
        question = self.question_repository.get_by_id(question_record_id)
        if question is None:
            raise ValueError(f"Interview question does not exist: {question_record_id}")

        evaluation = self.evaluator.evaluate(
            question_id=question.question_id,
            question_text=question.question_text,
            reference_answer=question.reference_answer,
            user_answer=user_answer,
            category=question.category,
        )
        profile = self.memory.record_interview_score(
            user_id=user_id,
            question_id=question.question_id,
            score=evaluation.score,
            category=question.category,
            skills=self._skills_for_question(question),
            weak_topics=evaluation.missing_points or [question.category],
            feedback=evaluation.to_dict(),
        )
        return InterviewAnswerResult(
            user_id=user_id,
            question=self._to_prompt(question, reason="answered"),
            evaluation=evaluation,
            profile=profile.to_dict(),
        )

    def _select_question(
        self,
        questions: list[InterviewQuestionRecord],
        weak_topics: list[str],
        learned_topics: list[str],
    ) -> InterviewQuestionRecord:
        prioritized = [question for question in questions if question.reference_answer]
        pool = prioritized or questions

        for topic in weak_topics:
            matched = self._find_match(pool, topic)
            if matched:
                return matched

        for topic in learned_topics:
            matched = self._find_match(pool, topic)
            if matched:
                return matched

        for topic in ["ReAct", "Agent", "RAG", "Memory"]:
            matched = self._find_match(pool, topic)
            if matched:
                return matched

        return sorted(pool, key=lambda question: question.question_id)[0]

    def _find_match(
        self,
        questions: list[InterviewQuestionRecord],
        topic: str,
    ) -> InterviewQuestionRecord | None:
        needle = topic.lower()
        for question in sorted(questions, key=lambda item: item.question_id):
            haystack = " ".join(
                [
                    question.category,
                    question.question_text,
                    question.reference_answer,
                    question.tags_json,
                ]
            ).lower()
            if needle and needle in haystack:
                return question
        return None

    def _selection_reason(
        self,
        question: InterviewQuestionRecord,
        weak_topics: list[str],
        learned_topics: list[str],
    ) -> str:
        haystack = f"{question.category} {question.question_text} {question.tags_json}".lower()
        for topic in weak_topics:
            if topic.lower() in haystack:
                return f"matched weak topic: {topic}"
        for topic in learned_topics:
            if topic.lower() in haystack:
                return f"matched learned topic: {topic}"
        return "default interview practice question"

    def _to_prompt(
        self,
        question: InterviewQuestionRecord,
        reason: str,
    ) -> InterviewQuestionPrompt:
        return InterviewQuestionPrompt(
            id=question.id,
            repo_id=question.repo_id,
            question_id=question.question_id,
            category=question.category,
            question_text=question.question_text,
            tags=json.loads(question.tags_json or "[]"),
            reason=reason,
        )

    def _skills_for_question(self, question: InterviewQuestionRecord) -> list[str]:
        category = question.category.lower()
        text = f"{question.question_text} {question.tags_json}".lower()
        skills: list[str] = []
        if "react" in text or "agent" in category or "agent" in text:
            skills.append("react")
        if "tool" in text or "工具" in text:
            skills.append("tool_calling")
        if "rag" in category or "rag" in text:
            skills.append("rag")
        if "memory" in category or "memory" in text or "记忆" in text:
            skills.append("memory")
        if "debug" in text or "error" in text or "错误" in text:
            skills.append("debugging")
        if "test" in text or "测试" in text:
            skills.append("testing")
        skills.append("interview_expression")
        return normalize_skills(skills)
