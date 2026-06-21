"""Parse interview questions, match answers, and index them for retrieval."""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.engine import Engine

from devmentor.db.repositories import InterviewQuestionRepository
from devmentor.rag.chunker import Chunk
from devmentor.rag.embeddings import EmbeddingProvider, get_embedding_provider
from devmentor.rag.indexer import RAGIndexer
from devmentor.rag.vector_store import ChromaVectorStore

CATEGORY_HEADING_PATTERN = re.compile(r"^###\s+(?:<strong>)?(\d+)\.\s*(.+?)(?:</strong>)?\s*$")
QUESTION_PATTERN = re.compile(r"^\s*(\d+)\.\s+(.+?)\s*$")
ANSWER_HEADING_PATTERN = re.compile(
    r"^####\s+(?:<strong>)?(\d+)\.(\d+)\s+(.+?)(?:</strong>)?\s*$"
)
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")

CATEGORY_KEYWORDS = {
    "LLM": ["llm", "large language model", "大语言模型"],
    "VLM": ["vlm", "多模态", "视觉"],
    "RAG": ["rag", "检索", "知识库"],
    "Agent": ["agent", "智能体"],
    "RLHF": ["rlhf", "ppo", "dpo", "grpo", "对齐", "强化学习"],
    "Evaluation": ["evaluation", "eval", "评估", "评测"],
}


@dataclass(frozen=True)
class InterviewQuestion:
    """Parsed interview question with optional matched reference answer."""

    id: str
    repo_id: str
    source_path: str
    answer_source_path: str | None
    question_id: str
    category: str
    question_text: str
    reference_answer: str = ""
    tags: list[str] = field(default_factory=list)


class InterviewParser:
    """Parse hello-agents style interview question and answer files."""

    def __init__(
        self,
        engine: Engine | None = None,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.repository = InterviewQuestionRepository(engine=engine)
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider or get_embedding_provider()

    def parse_extra_chapter(
        self,
        extra_chapter_path: str | Path,
        repo_id: str,
        repo_root: str | Path | None = None,
    ) -> list[InterviewQuestion]:
        """Find question and answer files in Extra-Chapter and parse them."""
        extra_path = Path(extra_chapter_path).expanduser().resolve()
        if not extra_path.exists() or not extra_path.is_dir():
            raise FileNotFoundError(f"Extra-Chapter path does not exist: {extra_path}")

        question_path = self.find_question_file(extra_path)
        answer_path = self.find_answer_file(extra_path)
        return self.parse_files(
            question_path=question_path,
            answer_path=answer_path,
            repo_id=repo_id,
            repo_root=repo_root,
        )

    def parse_files(
        self,
        question_path: str | Path,
        repo_id: str,
        answer_path: str | Path | None = None,
        repo_root: str | Path | None = None,
    ) -> list[InterviewQuestion]:
        """Parse question and optional answer files."""
        question_file = Path(question_path).expanduser().resolve()
        answer_file = Path(answer_path).expanduser().resolve() if answer_path else None
        if not question_file.exists():
            raise FileNotFoundError(f"Question file does not exist: {question_file}")
        if answer_file is not None and not answer_file.exists():
            raise FileNotFoundError(f"Answer file does not exist: {answer_file}")

        root = Path(repo_root).expanduser().resolve() if repo_root else question_file.parent.parent
        source_path = question_file.relative_to(root).as_posix()
        answer_source_path = answer_file.relative_to(root).as_posix() if answer_file else None
        answers = (
            self._parse_answers(answer_file.read_text(encoding="utf-8"))
            if answer_file
            else {}
        )
        return self._parse_questions(
            text=question_file.read_text(encoding="utf-8"),
            repo_id=repo_id,
            source_path=source_path,
            answer_source_path=answer_source_path,
            answers=answers,
        )

    def save_questions(self, questions: list[InterviewQuestion]) -> None:
        """Persist parsed questions to SQLite."""
        self.repository.replace_questions(questions)

    def index_questions(self, questions: list[InterviewQuestion]) -> int:
        """Write parsed questions to Chroma interview_qa collection."""
        vector_store = self.vector_store or ChromaVectorStore()
        indexer = RAGIndexer(
            vector_store=vector_store,
            embedding_provider=self.embedding_provider,
        )
        return indexer.index_chunks([self._question_to_chunk(question) for question in questions])

    def parse_save_and_index(
        self,
        extra_chapter_path: str | Path,
        repo_id: str,
        repo_root: str | Path | None = None,
    ) -> list[InterviewQuestion]:
        """Parse Extra-Chapter, save questions, and index them into Chroma."""
        questions = self.parse_extra_chapter(
            extra_chapter_path,
            repo_id=repo_id,
            repo_root=repo_root,
        )
        self.save_questions(questions)
        self.index_questions(questions)
        return questions

    def find_question_file(self, extra_chapter_path: Path) -> Path:
        """Return the likely interview question summary file."""
        candidates = [
            path
            for path in extra_chapter_path.glob("*.md")
            if "面试" in path.name and "参考答案" not in path.name
        ]
        if not candidates:
            raise FileNotFoundError("Could not find interview question file in Extra-Chapter")
        return sorted(candidates)[0]

    def find_answer_file(self, extra_chapter_path: Path) -> Path | None:
        """Return the likely reference answer file if present."""
        candidates = [path for path in extra_chapter_path.glob("*.md") if "参考答案" in path.name]
        return sorted(candidates)[0] if candidates else None

    def _parse_questions(
        self,
        text: str,
        repo_id: str,
        source_path: str,
        answer_source_path: str | None,
        answers: dict[str, str],
    ) -> list[InterviewQuestion]:
        questions: list[InterviewQuestion] = []
        category_number = ""
        category_title = ""
        category = "General"

        for line in text.splitlines():
            heading_match = CATEGORY_HEADING_PATTERN.match(line)
            if heading_match:
                category_number = heading_match.group(1)
                category_title = self._clean_text(heading_match.group(2))
                category = self._extract_category(category_title)
                continue

            question_match = QUESTION_PATTERN.match(line)
            if not question_match or not category_number:
                continue

            local_number = question_match.group(1)
            question_text = self._clean_text(question_match.group(2))
            question_id = f"{category_number}.{local_number}"
            reference_answer = answers.get(question_id, "")
            tags = self._extract_tags(
                category=category,
                category_title=category_title,
                text=question_text,
            )
            questions.append(
                InterviewQuestion(
                    id=self._stable_id(
                        repo_id=repo_id,
                        source_path=source_path,
                        question_id=question_id,
                    ),
                    repo_id=repo_id,
                    source_path=source_path,
                    answer_source_path=answer_source_path,
                    question_id=question_id,
                    category=category,
                    question_text=question_text,
                    reference_answer=reference_answer,
                    tags=tags,
                )
            )

        return questions

    def _parse_answers(self, text: str) -> dict[str, str]:
        answers: dict[str, str] = {}
        current_key: str | None = None
        current_lines: list[str] = []

        def flush() -> None:
            nonlocal current_lines
            if current_key:
                answers[current_key] = self._clean_answer("\n".join(current_lines))
            current_lines = []

        for line in text.splitlines():
            match = ANSWER_HEADING_PATTERN.match(line)
            if match:
                flush()
                current_key = f"{match.group(1)}.{match.group(2)}"
                current_lines = []
                continue
            if current_key:
                current_lines.append(line)

        flush()
        return answers

    def _question_to_chunk(self, question: InterviewQuestion) -> Chunk:
        answer_text = question.reference_answer or "暂无参考答案"
        content = f"Q: {question.question_text}\n\nA: {answer_text}"
        return Chunk(
            id=question.id,
            repo_id=question.repo_id,
            source_type="interview_qa",
            source_path=question.source_path,
            title=f"{question.question_id} {question.category}",
            content=content,
            metadata={
                "repo_id": question.repo_id,
                "source_type": "interview_qa",
                "source_path": question.source_path,
                "answer_source_path": question.answer_source_path or "",
                "question_id": question.question_id,
                "category": question.category,
                "tags": ",".join(question.tags),
                "heading_path": f"Interview > {question.category} > {question.question_id}",
            },
        )

    def _extract_category(self, title: str) -> str:
        lowered = title.lower()
        if "模型评估" in title or "Agent 评估" in title:
            return "Evaluation"
        for category, keywords in CATEGORY_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                return category
        return title.replace("八股", "").strip() or "General"

    def _extract_tags(self, category: str, category_title: str, text: str) -> list[str]:
        tags = {category}
        lowered = f"{category_title} {text}".lower()
        for tag, keywords in CATEGORY_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                tags.add(tag)
        return sorted(tags)

    def _clean_text(self, text: str) -> str:
        cleaned = HTML_TAG_PATTERN.sub("", text)
        return cleaned.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").strip()

    def _clean_answer(self, text: str) -> str:
        lines = [line.rstrip() for line in text.splitlines()]
        while lines and not lines[0].strip():
            lines.pop(0)
        return "\n".join(lines).strip()

    def _stable_id(self, repo_id: str, source_path: str, question_id: str) -> str:
        raw_value = f"{repo_id}|{source_path}|{question_id}"
        return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()
