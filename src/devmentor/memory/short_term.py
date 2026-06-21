"""Short-term memory records for steps, debug cases, and interview scores."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from devmentor.db.database import get_engine, init_db
from devmentor.db.schema import DebugCaseRecord, InterviewScoreRecord, UserStepResultRecord
from devmentor.memory.profile import infer_step_skills, normalize_skills


class ShortTermMemory:
    """Persist user activity history without applying long-term scoring rules."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def record_step_result(
        self,
        user_id: str,
        step: dict[str, Any],
        passed: bool,
        skipped: bool = False,
        session_id: str = "",
        feedback: str = "",
        skills: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> UserStepResultRecord:
        """Save the result of one learning step."""
        resolved_skills = normalize_skills(skills or infer_step_skills(step))
        with Session(self.engine) as session:
            record = UserStepResultRecord(
                id=f"step_result_{uuid.uuid4().hex}",
                user_id=user_id,
                session_id=session_id,
                step_id=str(step.get("id", "")),
                step_title=str(step.get("title", "")),
                passed=passed,
                skipped=skipped,
                skills_json=json.dumps(resolved_skills, ensure_ascii=False),
                feedback=feedback,
                metadata_json=json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True),
            )
            session.add(record)
            session.commit()
            session.refresh(record)
            return record

    def record_debug_case(
        self,
        user_id: str,
        error_log: str,
        resolved: bool,
        session_id: str = "",
        step_id: str = "",
        step_title: str = "",
        resolution_notes: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> DebugCaseRecord:
        """Save one debug case."""
        with Session(self.engine) as session:
            record = DebugCaseRecord(
                id=f"debug_case_{uuid.uuid4().hex}",
                user_id=user_id,
                session_id=session_id,
                step_id=step_id,
                step_title=step_title,
                error_log=error_log,
                resolved=resolved,
                resolution_notes=resolution_notes,
                metadata_json=json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True),
            )
            session.add(record)
            session.commit()
            session.refresh(record)
            return record

    def record_interview_score(
        self,
        user_id: str,
        question_id: str,
        score: float,
        category: str = "",
        skills: list[str] | None = None,
        weak_topics: list[str] | None = None,
        feedback: dict[str, Any] | None = None,
    ) -> InterviewScoreRecord:
        """Save one interview practice score."""
        with Session(self.engine) as session:
            record = InterviewScoreRecord(
                id=f"interview_score_{uuid.uuid4().hex}",
                user_id=user_id,
                question_id=question_id,
                category=category,
                score=score,
                skills_json=json.dumps(normalize_skills(skills or []), ensure_ascii=False),
                weak_topics_json=json.dumps(weak_topics or [], ensure_ascii=False),
                feedback_json=json.dumps(feedback or {}, ensure_ascii=False, sort_keys=True),
            )
            session.add(record)
            session.commit()
            session.refresh(record)
            return record

    def list_step_results(self, user_id: str) -> list[UserStepResultRecord]:
        """Return step history for a user."""
        with Session(self.engine) as session:
            return list(
                session.exec(
                    select(UserStepResultRecord)
                    .where(UserStepResultRecord.user_id == user_id)
                    .order_by(UserStepResultRecord.created_at)
                ).all()
            )

    def list_debug_cases(self, user_id: str) -> list[DebugCaseRecord]:
        """Return debug cases for a user."""
        with Session(self.engine) as session:
            return list(
                session.exec(
                    select(DebugCaseRecord)
                    .where(DebugCaseRecord.user_id == user_id)
                    .order_by(DebugCaseRecord.created_at)
                ).all()
            )

    def list_interview_scores(self, user_id: str) -> list[InterviewScoreRecord]:
        """Return interview score history for a user."""
        with Session(self.engine) as session:
            return list(
                session.exec(
                    select(InterviewScoreRecord)
                    .where(InterviewScoreRecord.user_id == user_id)
                    .order_by(InterviewScoreRecord.created_at)
                ).all()
            )
