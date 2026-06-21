"""Interview answer evaluator."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol


class EvaluatorLLM(Protocol):
    """Small optional LLM protocol for detailed interview feedback."""

    def generate(self, prompt: str, variables: dict[str, Any]) -> str:
        """Generate evaluation feedback."""


@dataclass(frozen=True)
class ScoreBreakdown:
    """Score breakdown for the required interview dimensions."""

    concept_accuracy: float
    mechanism_understanding: float
    project_connection: float
    engineering_detail: float
    expression_structure: float

    @property
    def total(self) -> float:
        """Return total score in the 0-100 range."""
        return round(
            self.concept_accuracy
            + self.mechanism_understanding
            + self.project_connection
            + self.engineering_detail
            + self.expression_structure,
            2,
        )

    def to_dict(self) -> dict[str, float]:
        """Return a JSON-friendly representation."""
        return asdict(self)


@dataclass(frozen=True)
class EvaluationResult:
    """Structured evaluation for one interview answer."""

    question_id: str
    score: float
    dimensions: ScoreBreakdown
    reference_answer: str
    missing_points: list[str] = field(default_factory=list)
    improvement_suggestions: list[str] = field(default_factory=list)
    improved_answer: str = ""
    follow_up_questions: list[str] = field(default_factory=list)
    obvious_errors: list[str] = field(default_factory=list)
    llm_feedback: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly representation."""
        data = asdict(self)
        data["dimensions"] = self.dimensions.to_dict()
        return data


class AnswerEvaluator:
    """Score interview answers with deterministic rules and optional LLM feedback."""

    PROJECT_MARKERS = {
        "project",
        "implementation",
        "implement",
        "code",
        "class",
        "function",
        "test",
        "pytest",
        "agentstate",
        "tool",
        "prompt",
        "trace",
        "项目",
        "实现",
        "代码",
        "测试",
        "工具",
        "状态",
    }
    ENGINEERING_MARKERS = {
        "pytest",
        "test",
        "error",
        "exception",
        "traceback",
        "max_iterations",
        "state",
        "trace",
        "interface",
        "parser",
        "测试",
        "异常",
        "错误",
        "状态",
        "接口",
    }
    MECHANISM_MARKERS = {
        "thought",
        "action",
        "observation",
        "final",
        "loop",
        "reasoning",
        "tool",
        "state",
        "retrieve",
        "rerank",
        "memory",
        "循环",
        "推理",
        "观察",
        "工具",
        "状态",
        "检索",
        "记忆",
    }
    ERROR_PATTERNS = {
        "react does not need tools": "ReAct normally relies on actions/tools.",
        "agent has no state": "Agent execution usually needs state or trace.",
        "只调用一次": "Agent workflows usually involve iterative control.",
        "不需要工具": "Tool use is central to many Agent/ReAct answers.",
        "没有状态": "State is important for controlled Agent execution.",
    }

    def __init__(self, llm: EvaluatorLLM | None = None) -> None:
        self.llm = llm

    def evaluate(
        self,
        question_id: str,
        question_text: str,
        reference_answer: str,
        user_answer: str,
        category: str = "",
    ) -> EvaluationResult:
        """Evaluate one answer and return structured feedback."""
        keywords = self.extract_keywords(reference_answer or question_text)
        covered_keywords = self._covered_keywords(user_answer, keywords)
        coverage = len(covered_keywords) / len(keywords) if keywords else 0.0
        obvious_errors = self._detect_obvious_errors(user_answer)

        concept_score = max(0.0, coverage * 25 - len(obvious_errors) * 5)
        mechanism_score = self._marker_score(user_answer, self.MECHANISM_MARKERS, 25)
        project_score = self._marker_score(user_answer, self.PROJECT_MARKERS, 20)
        engineering_score = self._marker_score(user_answer, self.ENGINEERING_MARKERS, 15)
        expression_score = self._expression_score(user_answer)

        dimensions = ScoreBreakdown(
            concept_accuracy=round(min(25.0, concept_score), 2),
            mechanism_understanding=round(mechanism_score, 2),
            project_connection=round(project_score, 2),
            engineering_detail=round(engineering_score, 2),
            expression_structure=round(expression_score, 2),
        )
        missing_points = self._missing_points(keywords, covered_keywords)
        suggestions = self._suggestions(
            missing_points=missing_points,
            project_score=project_score,
            engineering_score=engineering_score,
            obvious_errors=obvious_errors,
        )
        improved_answer = self._improve_answer(
            question_text=question_text,
            user_answer=user_answer,
            reference_answer=reference_answer,
            missing_points=missing_points,
        )
        follow_ups = self._follow_up_questions(category=category, missing_points=missing_points)
        llm_feedback = self._llm_feedback(
            question_text=question_text,
            reference_answer=reference_answer,
            user_answer=user_answer,
            dimensions=dimensions,
        )

        return EvaluationResult(
            question_id=question_id,
            score=dimensions.total,
            dimensions=dimensions,
            reference_answer=reference_answer,
            missing_points=missing_points,
            improvement_suggestions=suggestions,
            improved_answer=improved_answer,
            follow_up_questions=follow_ups,
            obvious_errors=obvious_errors,
            llm_feedback=llm_feedback,
            metadata={
                "category": category,
                "keyword_count": len(keywords),
                "covered_keyword_count": len(covered_keywords),
                "keyword_coverage": round(coverage, 4),
                "strategy": "rules_with_optional_llm" if self.llm else "rules",
            },
        )

    def extract_keywords(self, reference_answer: str, limit: int = 16) -> list[str]:
        """Extract scoring keywords from a reference answer."""
        tokens = self._tokens(reference_answer)
        stopwords = {
            "the",
            "and",
            "with",
            "that",
            "this",
            "for",
            "are",
            "can",
            "into",
            "from",
            "一个",
            "以及",
            "通过",
            "可以",
            "需要",
            "包括",
        }
        counts: dict[str, int] = {}
        for token in tokens:
            if len(token) < 2 or token in stopwords:
                continue
            counts[token] = counts.get(token, 0) + 1
        ranked = sorted(counts, key=lambda token: (-counts[token], token))
        return ranked[:limit]

    def _covered_keywords(self, user_answer: str, keywords: list[str]) -> set[str]:
        answer_tokens = set(self._tokens(user_answer))
        lowered_answer = user_answer.lower()
        return {
            keyword
            for keyword in keywords
            if keyword in answer_tokens or keyword.lower() in lowered_answer
        }

    def _missing_points(self, keywords: list[str], covered_keywords: set[str]) -> list[str]:
        return [keyword for keyword in keywords if keyword not in covered_keywords][:8]

    def _marker_score(self, user_answer: str, markers: set[str], max_score: int) -> float:
        lowered_answer = user_answer.lower()
        hits = sum(1 for marker in markers if marker.lower() in lowered_answer)
        return min(float(max_score), hits / 4 * max_score)

    def _expression_score(self, user_answer: str) -> float:
        answer = user_answer.strip()
        if not answer:
            return 0.0
        score = 4.0
        if len(answer) >= 80:
            score += 4.0
        if len(answer) >= 180:
            score += 3.0
        if any(marker in answer for marker in ["1.", "2.", "-", "首先", "其次", "最后"]):
            score += 2.0
        if any(marker in answer.lower() for marker in ["because", "therefore", "所以", "因此"]):
            score += 2.0
        return min(15.0, score)

    def _detect_obvious_errors(self, user_answer: str) -> list[str]:
        lowered_answer = user_answer.lower()
        return [
            message
            for pattern, message in self.ERROR_PATTERNS.items()
            if pattern in lowered_answer
        ]

    def _suggestions(
        self,
        missing_points: list[str],
        project_score: float,
        engineering_score: float,
        obvious_errors: list[str],
    ) -> list[str]:
        suggestions: list[str] = []
        if missing_points:
            suggestions.append(f"补上这些关键词或概念：{', '.join(missing_points[:5])}")
        if project_score < 10:
            suggestions.append("把概念落到你的最小 Agent 项目实现上。")
        if engineering_score < 8:
            suggestions.append("补充测试、异常处理、状态或 trace 等工程细节。")
        if obvious_errors:
            suggestions.append("先修正明显错误，再展开回答。")
        return suggestions or ["回答覆盖较好，可以继续补充取舍和边界条件。"]

    def _improve_answer(
        self,
        question_text: str,
        user_answer: str,
        reference_answer: str,
        missing_points: list[str],
    ) -> str:
        base = user_answer.strip() or f"针对问题：{question_text}"
        reference_hint = self._first_sentence(reference_answer)
        missing_hint = ", ".join(missing_points[:4])
        parts = [base]
        if reference_hint:
            parts.append(f"核心补充：{reference_hint}")
        if missing_hint:
            parts.append(f"还应明确：{missing_hint}。")
        parts.append("最后结合项目说明你会如何实现、测试和处理异常。")
        return " ".join(parts)

    def _follow_up_questions(self, category: str, missing_points: list[str]) -> list[str]:
        topic = missing_points[0] if missing_points else category or "这个机制"
        return [
            f"如果 {topic} 没有处理好，系统会出现什么问题？",
            "你会用什么测试证明自己的实现是正确的？",
        ]

    def _llm_feedback(
        self,
        question_text: str,
        reference_answer: str,
        user_answer: str,
        dimensions: ScoreBreakdown,
    ) -> str:
        if self.llm is None:
            return ""
        return self.llm.generate(
            "Evaluate the interview answer and add concise qualitative feedback.",
            {
                "question_text": question_text,
                "reference_answer": reference_answer,
                "user_answer": user_answer,
                "dimensions": dimensions.to_dict(),
            },
        )

    def _tokens(self, text: str) -> list[str]:
        return re.findall(r"[a-zA-Z][a-zA-Z0-9_+-]*|[\u4e00-\u9fff]{2,}", text.lower())

    def _first_sentence(self, text: str) -> str:
        stripped = text.strip()
        if not stripped:
            return ""
        return re.split(r"[。.!?\n]", stripped, maxsplit=1)[0].strip()
