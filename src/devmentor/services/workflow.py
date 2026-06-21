"""Application workflow service shared by API and CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.engine import Engine

from devmentor.agents.graph import LearningGraph
from devmentor.db.repositories import LearningRouteRepository, RepoMetadataRepository
from devmentor.interview.interviewer import InterviewAgent
from devmentor.interview.question_parser import InterviewParser
from devmentor.llm import get_chat_llm
from devmentor.planner.course_planner import LearningRoute, LearningRoutePlanner
from devmentor.rag.chunker import Chunker
from devmentor.rag.embeddings import EmbeddingProvider, get_embedding_provider
from devmentor.rag.indexer import RAGIndexer
from devmentor.rag.vector_store import ChromaVectorStore
from devmentor.repo.loader import RepoLoader
from devmentor.repo.markdown_parser import MarkdownParser
from devmentor.repo.scanner import RepoScanResult


class WorkflowService:
    """Coordinate repository loading, indexing, learning, and interview practice."""

    def __init__(
        self,
        engine: Engine | None = None,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.engine = engine
        self.embedding_provider = embedding_provider or get_embedding_provider()
        self.vector_store = vector_store or ChromaVectorStore()
        self.repo_metadata = RepoMetadataRepository(engine=engine)

    def load_repo(self, source: str, reuse_existing: bool = True) -> RepoScanResult:
        """Load and scan a GitHub URL or local repository path."""
        loader = RepoLoader(engine=self.engine)
        return loader.load(source=source, reuse_existing=reuse_existing)

    def index_repo(self, repo_id: str) -> dict[str, Any]:
        """Parse repository docs, save chunks, index Chroma, and index interview QA."""
        repo_record = self._resolve_repo(repo_id)
        repo_root = Path(repo_record.local_path)
        parser = MarkdownParser()
        chunker = Chunker(engine=self.engine)
        chunks_saved = 0

        scan_result = RepoLoader(engine=self.engine).scanner.scan(
            repo_id=repo_record.repo_id,
            local_path=repo_root,
        )
        for relative_path in scan_result.markdown_files:
            document = parser.parse_file(
                repo_root / relative_path,
                repo_id=repo_record.repo_id,
                repo_root=repo_root,
            )
            chunks_saved += len(chunker.chunk_and_save(document))

        indexed_chunks = RAGIndexer(
            vector_store=self.vector_store,
            embedding_provider=self.embedding_provider,
            engine=self.engine,
        ).index_repo(repo_record.repo_id)

        interview_questions = 0
        extra_chapter = repo_root / "Extra-Chapter"
        if extra_chapter.exists():
            questions = InterviewParser(
                engine=self.engine,
                vector_store=self.vector_store,
                embedding_provider=self.embedding_provider,
            ).parse_save_and_index(
                extra_chapter,
                repo_id=repo_record.repo_id,
                repo_root=repo_root,
            )
            interview_questions = len(questions)

        return {
            "repo_id": repo_record.repo_id,
            "local_path": repo_record.local_path,
            "chunks_saved": chunks_saved,
            "indexed_chunks": indexed_chunks,
            "interview_questions": interview_questions,
            "collections": {
                name: self.vector_store.count(name)
                for name in [
                    "course_docs",
                    "code_docs",
                    "interview_qa",
                    "user_memory",
                    "debug_cases",
                ]
            },
        }

    def plan(self, goal: str, repo_id: str = "") -> dict[str, Any]:
        """Create and persist a learning route."""
        route = LearningRoutePlanner(engine=self.engine).plan(user_goal=goal, save=True)
        return self._route_to_dict(route=route, repo_id=repo_id)

    def start_session(
        self,
        goal: str | None = None,
        route_id: str | None = None,
        user_id: str = "default_user",
    ) -> dict[str, Any]:
        """Start a learning session from a route id or goal."""
        resolved_goal = goal
        if route_id:
            route = LearningRouteRepository(engine=self.engine).get_route(route_id)
            if route is None:
                raise ValueError(f"Learning route does not exist: {route_id}")
            resolved_goal = route.user_goal
        if not resolved_goal:
            raise ValueError("Either goal or route_id is required")
        return dict(
            LearningGraph(engine=self.engine, llm=get_chat_llm()).start_session(
                resolved_goal,
                user_id=user_id,
            )
        )

    def handle_feedback(
        self,
        session_id: str,
        feedback: str,
        error_log: str = "",
    ) -> dict[str, Any]:
        """Handle learning feedback for an active session."""
        combined_feedback = feedback
        if error_log:
            combined_feedback = f"{feedback}\n\n{error_log}".strip()
        return dict(
            LearningGraph(engine=self.engine, llm=get_chat_llm()).handle_feedback(
                session_id,
                combined_feedback,
            )
        )

    def next_interview_question(
        self,
        user_id: str,
        repo_id: str = "hello-agents",
        learned_topics: list[str] | None = None,
    ) -> dict[str, Any]:
        """Return one interview question."""
        resolved_repo_id = self._resolve_repo_id_if_possible(repo_id)
        return InterviewAgent(
            engine=self.engine,
            vector_store=self.vector_store,
            embedding_provider=self.embedding_provider,
            llm=get_chat_llm(),
        ).next_question(
            user_id=user_id,
            repo_id=resolved_repo_id,
            learned_topics=learned_topics or [],
        ).to_dict()

    def answer_interview_question(
        self,
        user_id: str,
        question_record_id: str,
        answer: str,
    ) -> dict[str, Any]:
        """Evaluate an interview answer and update memory."""
        return InterviewAgent(
            engine=self.engine,
            vector_store=self.vector_store,
            embedding_provider=self.embedding_provider,
            llm=get_chat_llm(),
        ).evaluate_answer(
            user_id=user_id,
            question_record_id=question_record_id,
            user_answer=answer,
        ).to_dict()

    def _resolve_repo(self, repo_id: str):
        resolved_repo_id = self._resolve_repo_id_if_possible(repo_id)
        record = self.repo_metadata.get_by_repo_id(resolved_repo_id)
        if record is None:
            raise ValueError(f"Repository is not loaded: {repo_id}")
        return record

    def _resolve_repo_id_if_possible(self, repo_id: str) -> str:
        if self.repo_metadata.get_by_repo_id(repo_id) is not None:
            return repo_id
        prefixed = f"datawhalechina__{repo_id}"
        if self.repo_metadata.get_by_repo_id(prefixed) is not None:
            return prefixed
        return repo_id

    def _route_to_dict(self, route: LearningRoute, repo_id: str = "") -> dict[str, Any]:
        return {
            "id": route.id,
            "repo_id": repo_id,
            "user_goal": route.user_goal,
            "title": route.title,
            "description": route.description,
            "status": route.status,
            "tasks": [
                {
                    "id": task.id,
                    "title": task.title,
                    "description": task.description,
                    "status": task.status,
                    "steps": [
                        {
                            "id": step.id,
                            "title": step.title,
                            "status": step.status,
                            "acceptance_criteria": step.acceptance_criteria,
                        }
                        for step in task.steps
                    ],
                }
                for task in route.tasks
            ],
        }
