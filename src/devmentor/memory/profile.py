"""User skill profile models and persistence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session

from devmentor.db.database import get_engine, init_db
from devmentor.db.schema import UserSkillProfileRecord

SKILL_FIELDS = (
    "react",
    "tool_calling",
    "rag",
    "memory",
    "debugging",
    "testing",
    "project_expression",
    "interview_expression",
)


@dataclass
class UserSkillProfile:
    """Long-term skill profile for one user."""

    user_id: str
    react: float = 0.0
    tool_calling: float = 0.0
    rag: float = 0.0
    memory: float = 0.0
    debugging: float = 0.0
    testing: float = 0.0
    project_expression: float = 0.0
    interview_expression: float = 0.0
    confidence: dict[str, float] = field(default_factory=dict)
    weak_topics: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for skill in SKILL_FIELDS:
            self.confidence.setdefault(skill, 1.0)

    def apply_delta(self, skills: list[str], delta: float) -> None:
        """Apply a bounded score delta to one or more skills."""
        for skill in normalize_skills(skills):
            current_value = float(getattr(self, skill))
            setattr(self, skill, clamp(current_value + delta))

    def apply_confidence_delta(self, skills: list[str], delta: float) -> None:
        """Apply a bounded confidence delta."""
        for skill in normalize_skills(skills):
            self.confidence[skill] = clamp(float(self.confidence.get(skill, 1.0)) + delta)

    def add_weak_topics(self, topics: list[str]) -> None:
        """Merge weak topics while preserving insertion order."""
        for topic in topics:
            normalized = topic.strip()
            if normalized and normalized not in self.weak_topics:
                self.weak_topics.append(normalized)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly representation."""
        return asdict(self)


class UserSkillProfileStore:
    """Persist and load user skill profiles."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)

    def get_or_create(self, user_id: str) -> UserSkillProfile:
        """Return an existing profile or a fresh default profile."""
        with Session(self.engine) as session:
            record = session.get(UserSkillProfileRecord, user_id)
            if record is None:
                profile = UserSkillProfile(user_id=user_id)
                session.add(self._to_record(profile))
                session.commit()
                return profile
            return self._from_record(record)

    def save(self, profile: UserSkillProfile) -> UserSkillProfile:
        """Upsert a profile."""
        with Session(self.engine) as session:
            record = session.get(UserSkillProfileRecord, profile.user_id)
            if record is None:
                record = self._to_record(profile)
                session.add(record)
            else:
                self._apply_profile(record, profile)
            session.commit()
            session.refresh(record)
            return self._from_record(record)

    def _to_record(self, profile: UserSkillProfile) -> UserSkillProfileRecord:
        record = UserSkillProfileRecord(user_id=profile.user_id)
        self._apply_profile(record, profile)
        return record

    def _apply_profile(
        self,
        record: UserSkillProfileRecord,
        profile: UserSkillProfile,
    ) -> None:
        for skill in SKILL_FIELDS:
            setattr(record, skill, float(getattr(profile, skill)))
        record.confidence_json = json.dumps(profile.confidence, ensure_ascii=False, sort_keys=True)
        record.weak_topics_json = json.dumps(profile.weak_topics, ensure_ascii=False)
        record.metadata_json = json.dumps(profile.metadata, ensure_ascii=False, sort_keys=True)
        record.updated_at = datetime.now(UTC)

    def _from_record(self, record: UserSkillProfileRecord) -> UserSkillProfile:
        return UserSkillProfile(
            user_id=record.user_id,
            react=record.react,
            tool_calling=record.tool_calling,
            rag=record.rag,
            memory=record.memory,
            debugging=record.debugging,
            testing=record.testing,
            project_expression=record.project_expression,
            interview_expression=record.interview_expression,
            confidence=json.loads(record.confidence_json or "{}"),
            weak_topics=json.loads(record.weak_topics_json or "[]"),
            metadata=json.loads(record.metadata_json or "{}"),
        )


def normalize_skills(skills: list[str] | tuple[str, ...] | set[str]) -> list[str]:
    """Filter and deduplicate known skills."""
    normalized: list[str] = []
    for skill in skills:
        key = skill.strip().lower().replace("-", "_")
        if key in SKILL_FIELDS and key not in normalized:
            normalized.append(key)
    return normalized


def infer_step_skills(step: dict[str, Any] | None) -> list[str]:
    """Infer profile skills related to a learning step."""
    if not step:
        return ["project_expression"]

    title = str(step.get("title", "")).lower()
    metadata = step.get("metadata", {}) if isinstance(step.get("metadata", {}), dict) else {}
    route = str(metadata.get("route", "")).lower()
    skills: list[str] = []

    if "react" in title or "react" in route or "agent" in title:
        skills.append("react")
    if "tool" in title or "calculator" in title:
        skills.append("tool_calling")
    if "rag" in title:
        skills.append("rag")
    if "memory" in title or "state" in title:
        skills.append("memory")
    if "error" in title or "debug" in title:
        skills.append("debugging")
    if "pytest" in title or "test" in title:
        skills.append("testing")
    if "interview" in title:
        skills.append("interview_expression")

    skills.append("project_expression")
    return normalize_skills(skills)


def clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    """Clamp profile values to a stable range."""
    return max(minimum, min(maximum, round(value, 4)))
