"""Persistence helpers for repository metadata and parsed content chunks."""

import json
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from devmentor.db.database import get_engine, init_db
from devmentor.db.schema import (
    DocumentChunk,
    InterviewQuestionRecord,
    LearningRouteRecord,
    LearningSessionRecord,
    LearningStepRecord,
    LearningTaskRecord,
    RepoMetadata,
    StepEventRecord,
)


class RepoScanResultLike(Protocol):
    """Shape required to persist repository scan metadata."""

    repo_id: str
    local_path: str
    markdown_files: list[str]
    code_files: list[str]
    interview_files: list[str]
    answer_files: list[str]
    faq_files: list[str]


class RepoMetadataRepository:
    """Store and retrieve repository scan metadata."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def save_scan_result(self, source: str, result: RepoScanResultLike) -> RepoMetadata:
        """Upsert metadata for a repository scan."""
        with Session(self.engine) as session:
            existing = session.exec(
                select(RepoMetadata).where(RepoMetadata.repo_id == result.repo_id)
            ).one_or_none()

            if existing is None:
                record = RepoMetadata(
                    repo_id=result.repo_id,
                    source=source,
                    local_path=result.local_path,
                )
                session.add(record)
            else:
                record = existing
                record.source = source
                record.local_path = result.local_path
                record.updated_at = datetime.now(UTC)

            record.markdown_count = len(result.markdown_files)
            record.code_count = len(result.code_files)
            record.interview_count = len(result.interview_files)
            record.answer_count = len(result.answer_files)
            record.faq_count = len(result.faq_files)

            session.commit()
            session.refresh(record)
            return record

    def get_by_repo_id(self, repo_id: str) -> RepoMetadata | None:
        """Return metadata for a repository if it has been scanned."""
        with Session(self.engine) as session:
            statement = select(RepoMetadata).where(RepoMetadata.repo_id == repo_id)
            return session.exec(statement).one_or_none()


class ChunkRepository:
    """Store and retrieve parsed content chunks."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def replace_chunks(self, chunks: list["ChunkLike"]) -> list[DocumentChunk]:
        """Replace existing chunks for the affected source files."""
        if not chunks:
            return []

        source_keys = {(chunk.repo_id, chunk.source_path) for chunk in chunks}
        records: list[DocumentChunk] = []

        with Session(self.engine) as session:
            for repo_id, source_path in source_keys:
                existing = session.exec(
                    select(DocumentChunk).where(
                        DocumentChunk.repo_id == repo_id,
                        DocumentChunk.source_path == source_path,
                    )
                ).all()
                for record in existing:
                    session.delete(record)

            for chunk in chunks:
                record = DocumentChunk(
                    id=chunk.id,
                    repo_id=chunk.repo_id,
                    source_type=chunk.source_type,
                    source_path=chunk.source_path,
                    title=chunk.title,
                    content=chunk.content,
                    metadata_json=json.dumps(chunk.metadata, ensure_ascii=False, sort_keys=True),
                )
                session.add(record)
                records.append(record)

            session.commit()
            for record in records:
                session.refresh(record)

        return records

    def list_by_repo_id(self, repo_id: str) -> list[DocumentChunk]:
        """Return chunks for a repository."""
        with Session(self.engine) as session:
            statement = select(DocumentChunk).where(DocumentChunk.repo_id == repo_id)
            return list(session.exec(statement).all())


class ChunkLike:
    """Structural type used to avoid coupling the database layer to the chunker."""

    id: str
    repo_id: str
    source_type: str
    source_path: str
    title: str
    content: str
    metadata: dict[str, object]


class InterviewQuestionRepository:
    """Store parsed interview questions."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def replace_questions(
        self,
        questions: list["InterviewQuestionLike"],
    ) -> list[InterviewQuestionRecord]:
        """Replace parsed questions for the affected source files."""
        if not questions:
            return []

        source_keys = {(question.repo_id, question.source_path) for question in questions}
        records: list[InterviewQuestionRecord] = []

        with Session(self.engine) as session:
            for repo_id, source_path in source_keys:
                existing = session.exec(
                    select(InterviewQuestionRecord).where(
                        InterviewQuestionRecord.repo_id == repo_id,
                        InterviewQuestionRecord.source_path == source_path,
                    )
                ).all()
                for record in existing:
                    session.delete(record)

            for question in questions:
                record = InterviewQuestionRecord(
                    id=question.id,
                    repo_id=question.repo_id,
                    source_path=question.source_path,
                    answer_source_path=question.answer_source_path,
                    question_id=question.question_id,
                    category=question.category,
                    question_text=question.question_text,
                    reference_answer=question.reference_answer or "",
                    tags_json=json.dumps(question.tags, ensure_ascii=False, sort_keys=True),
                )
                session.add(record)
                records.append(record)

            session.commit()
            for record in records:
                session.refresh(record)

        return records

    def list_by_repo_id(self, repo_id: str) -> list[InterviewQuestionRecord]:
        """Return parsed interview questions for a repository."""
        with Session(self.engine) as session:
            statement = select(InterviewQuestionRecord).where(
                InterviewQuestionRecord.repo_id == repo_id
            )
            return list(session.exec(statement).all())

    def get_by_id(self, question_id: str) -> InterviewQuestionRecord | None:
        """Return one interview question by primary id."""
        with Session(self.engine) as session:
            return session.get(InterviewQuestionRecord, question_id)

    def list_all(self) -> list[InterviewQuestionRecord]:
        """Return all parsed interview questions."""
        with Session(self.engine) as session:
            return list(session.exec(select(InterviewQuestionRecord)).all())


class InterviewQuestionLike:
    """Shape required to persist parsed interview questions."""

    id: str
    repo_id: str
    source_path: str
    answer_source_path: str | None
    question_id: str
    category: str
    question_text: str
    reference_answer: str
    tags: list[str]


class LearningRouteRepository:
    """Store generated learning routes, tasks, and steps."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def replace_route(self, route: "LearningRouteLike") -> LearningRouteRecord:
        """Replace a route and its nested tasks/steps."""
        with Session(self.engine) as session:
            existing_steps = session.exec(
                select(LearningStepRecord).where(LearningStepRecord.route_id == route.id)
            ).all()
            for record in existing_steps:
                session.delete(record)

            existing_tasks = session.exec(
                select(LearningTaskRecord).where(LearningTaskRecord.route_id == route.id)
            ).all()
            for record in existing_tasks:
                session.delete(record)

            existing_route = session.get(LearningRouteRecord, route.id)
            if existing_route is not None:
                session.delete(existing_route)
                session.flush()

            route_record = LearningRouteRecord(
                id=route.id,
                user_goal=route.user_goal,
                title=route.title,
                description=route.description,
                status=route.status,
                metadata_json=json.dumps(route.metadata, ensure_ascii=False, sort_keys=True),
            )
            session.add(route_record)

            for task_index, task in enumerate(route.tasks):
                session.add(
                    LearningTaskRecord(
                        id=task.id,
                        route_id=route.id,
                        title=task.title,
                        description=task.description,
                        order_index=task_index,
                        status=task.status,
                        metadata_json=json.dumps(task.metadata, ensure_ascii=False, sort_keys=True),
                    )
                )

                for step_index, step in enumerate(task.steps):
                    session.add(
                        LearningStepRecord(
                            id=step.id,
                            route_id=route.id,
                            task_id=task.id,
                            title=step.title,
                            order_index=step_index,
                            status=step.status,
                            theory_points_json=json.dumps(
                                step.theory_points,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                            acceptance_criteria_json=json.dumps(
                                step.acceptance_criteria,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                            common_mistakes_json=json.dumps(
                                step.common_mistakes,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                            related_sources_json=json.dumps(
                                step.related_sources,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                            metadata_json=json.dumps(
                                step.metadata,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                        )
                    )

            session.commit()
            session.refresh(route_record)
            return route_record

    def get_route(self, route_id: str) -> LearningRouteRecord | None:
        """Return a route record by id."""
        with Session(self.engine) as session:
            return session.get(LearningRouteRecord, route_id)

    def list_tasks(self, route_id: str) -> list[LearningTaskRecord]:
        """Return task records for a route."""
        with Session(self.engine) as session:
            statement = (
                select(LearningTaskRecord)
                .where(LearningTaskRecord.route_id == route_id)
                .order_by(LearningTaskRecord.order_index)
            )
            return list(session.exec(statement).all())

    def list_steps(self, route_id: str) -> list[LearningStepRecord]:
        """Return step records for a route."""
        with Session(self.engine) as session:
            statement = (
                select(LearningStepRecord)
                .where(LearningStepRecord.route_id == route_id)
                .order_by(LearningStepRecord.order_index)
            )
            return list(session.exec(statement).all())


class LearningRouteLike:
    """Shape required to persist a learning route."""

    id: str
    user_goal: str
    title: str
    description: str
    status: str
    metadata: dict[str, object]
    tasks: list["LearningTaskLike"]


class LearningTaskLike:
    """Shape required to persist a learning task."""

    id: str
    title: str
    description: str
    status: str
    metadata: dict[str, object]
    steps: list["LearningStepLike"]


class LearningStepLike:
    """Shape required to persist a learning step."""

    id: str
    title: str
    status: str
    theory_points: list[str]
    acceptance_criteria: list[str]
    common_mistakes: list[str]
    related_sources: list[str]
    metadata: dict[str, object]


class LearningSessionRepository:
    """Store learning session state and step events."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def save_session(
        self,
        session_id: str,
        user_goal: str,
        route_id: str,
        current_step_index: int,
        current_step_id: str,
        status: str = "ACTIVE",
        state: dict[str, object] | None = None,
        user_id: str = "default_user",
    ) -> LearningSessionRecord:
        """Create or update a learning session."""
        with Session(self.engine) as session:
            record = session.get(LearningSessionRecord, session_id)
            state_json = json.dumps(state or {}, ensure_ascii=False, sort_keys=True)
            if record is None:
                record = LearningSessionRecord(
                    id=session_id,
                    user_id=user_id,
                    user_goal=user_goal,
                    route_id=route_id,
                    current_step_index=current_step_index,
                    current_step_id=current_step_id,
                    status=status,
                    state_json=state_json,
                )
                session.add(record)
            else:
                record.user_id = user_id
                record.user_goal = user_goal
                record.route_id = route_id
                record.current_step_index = current_step_index
                record.current_step_id = current_step_id
                record.status = status
                record.state_json = state_json
                record.updated_at = datetime.now(UTC)

            session.commit()
            session.refresh(record)
            return record

    def get_session(self, session_id: str) -> LearningSessionRecord | None:
        """Return a learning session by id."""
        with Session(self.engine) as session:
            return session.get(LearningSessionRecord, session_id)

    def add_event(
        self,
        event_id: str,
        session_id: str,
        route_id: str,
        step_id: str,
        event_type: str,
        feedback: str = "",
        payload: dict[str, object] | None = None,
    ) -> StepEventRecord:
        """Persist a step event."""
        with Session(self.engine) as session:
            record = StepEventRecord(
                id=event_id,
                session_id=session_id,
                route_id=route_id,
                step_id=step_id,
                event_type=event_type,
                feedback=feedback,
                payload_json=json.dumps(payload or {}, ensure_ascii=False, sort_keys=True),
            )
            session.add(record)
            session.commit()
            session.refresh(record)
            return record

    def list_events(self, session_id: str) -> list[StepEventRecord]:
        """Return events for a session."""
        with Session(self.engine) as session:
            statement = (
                select(StepEventRecord)
                .where(StepEventRecord.session_id == session_id)
                .order_by(StepEventRecord.created_at)
            )
            return list(session.exec(statement).all())
