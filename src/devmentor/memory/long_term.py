"""Long-term memory updates and Chroma user memory writes."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from devmentor.db.database import get_engine, init_db
from devmentor.db.schema import SemanticMemoryRecord
from devmentor.memory.profile import (
    UserSkillProfile,
    UserSkillProfileStore,
    infer_step_skills,
    normalize_skills,
)
from devmentor.memory.short_term import ShortTermMemory
from devmentor.rag.embeddings import EmbeddingProvider, get_embedding_provider
from devmentor.rag.vector_store import ChromaVectorStore


class LongTermMemory:
    """Apply MVP profile rules and store important semantic memories."""

    def __init__(
        self,
        engine: Engine | None = None,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.engine = engine or get_engine()
        init_db(self.engine)
        self.profile_store = UserSkillProfileStore(engine=self.engine)
        self.short_term = ShortTermMemory(engine=self.engine)
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider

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
    ) -> UserSkillProfile:
        """Save a step result and update the profile."""
        resolved_skills = normalize_skills(skills or infer_step_skills(step))
        self.short_term.record_step_result(
            user_id=user_id,
            step=step,
            passed=passed,
            skipped=skipped,
            session_id=session_id,
            feedback=feedback,
            skills=resolved_skills,
            metadata=metadata,
        )
        profile = self.profile_store.get_or_create(user_id)
        if skipped:
            profile.apply_confidence_delta(resolved_skills, -0.1)
        elif passed:
            profile.apply_delta(resolved_skills, 0.05)
        else:
            profile.apply_delta(resolved_skills, -0.03)
        saved = self.profile_store.save(profile)
        if passed or skipped or feedback:
            self.write_semantic_memory(
                user_id=user_id,
                memory_type="step_result",
                content=(
                    f"Step {step.get('title', step.get('id', 'unknown'))}: "
                    f"passed={passed}, skipped={skipped}. {feedback}"
                ),
                metadata={
                    "step_id": str(step.get("id", "")),
                    "skills": resolved_skills,
                    "passed": passed,
                    "skipped": skipped,
                },
                importance=0.7 if passed else 0.5,
            )
        return saved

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
    ) -> UserSkillProfile:
        """Save a debug case and update debugging if it was resolved."""
        self.short_term.record_debug_case(
            user_id=user_id,
            error_log=error_log,
            resolved=resolved,
            session_id=session_id,
            step_id=step_id,
            step_title=step_title,
            resolution_notes=resolution_notes,
            metadata=metadata,
        )
        profile = self.profile_store.get_or_create(user_id)
        if resolved:
            profile.apply_delta(["debugging"], 0.04)
        saved = self.profile_store.save(profile)
        self.write_semantic_memory(
            user_id=user_id,
            memory_type="debug_case",
            content=f"Debug case for {step_title or step_id}: resolved={resolved}. {error_log}",
            metadata={
                "step_id": step_id,
                "resolved": resolved,
                "resolution_notes": resolution_notes,
            },
            importance=0.8 if resolved else 0.6,
        )
        return saved

    def record_interview_score(
        self,
        user_id: str,
        question_id: str,
        score: float,
        category: str = "",
        skills: list[str] | None = None,
        weak_topics: list[str] | None = None,
        feedback: dict[str, Any] | None = None,
    ) -> UserSkillProfile:
        """Save an interview score and update skill profile."""
        resolved_skills = normalize_skills(skills or self._skills_from_category(category))
        topics = weak_topics or ([category] if category else [])
        self.short_term.record_interview_score(
            user_id=user_id,
            question_id=question_id,
            score=score,
            category=category,
            skills=resolved_skills,
            weak_topics=topics if score < 60 else [],
            feedback=feedback,
        )
        profile = self.profile_store.get_or_create(user_id)
        if score >= 80:
            profile.apply_delta(resolved_skills, 0.05)
            profile.apply_delta(["interview_expression"], 0.05)
        elif score < 60:
            profile.apply_delta(resolved_skills, -0.05)
            profile.apply_delta(["interview_expression"], -0.05)
            profile.add_weak_topics(topics)
        saved = self.profile_store.save(profile)
        self.write_semantic_memory(
            user_id=user_id,
            memory_type="interview_score",
            content=f"Interview {question_id} in {category}: score={score}.",
            metadata={
                "question_id": question_id,
                "category": category,
                "score": score,
                "skills": resolved_skills,
            },
            importance=0.7,
        )
        return saved

    def get_profile(self, user_id: str) -> UserSkillProfile:
        """Return a user profile."""
        return self.profile_store.get_or_create(user_id)

    def weak_topics_for_interview(self, user_id: str) -> list[str]:
        """Return weak topics that a future interview node can prioritize."""
        return self.get_profile(user_id).weak_topics

    def write_semantic_memory(
        self,
        user_id: str,
        memory_type: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        importance: float = 0.5,
    ) -> str:
        """Persist an important memory to SQLite and Chroma user_memory."""
        memory_id = f"memory_{uuid.uuid4().hex}"
        merged_metadata = {
            "user_id": user_id,
            "memory_type": memory_type,
            "importance": importance,
            **(metadata or {}),
        }
        with Session(self.engine) as session:
            record = SemanticMemoryRecord(
                id=memory_id,
                user_id=user_id,
                memory_type=memory_type,
                content=content,
                importance=importance,
                metadata_json=json.dumps(merged_metadata, ensure_ascii=False, sort_keys=True),
            )
            session.add(record)
            session.commit()

        vector_store = self.vector_store or ChromaVectorStore()
        embedding_provider = self.embedding_provider or get_embedding_provider()
        try:
            vector_store.upsert(
                collection_name="user_memory",
                ids=[memory_id],
                documents=[content],
                embeddings=embedding_provider.embed_texts([content]),
                metadatas=[merged_metadata],
            )
        except Exception:
            # Chroma is an optional semantic recall layer here. SQLite is the source of truth
            # for memory records, so a local Chroma collection issue should not break learning.
            pass
        return memory_id

    def list_semantic_memories(self, user_id: str) -> list[SemanticMemoryRecord]:
        """Return persisted semantic memories for a user."""
        with Session(self.engine) as session:
            return list(
                session.exec(
                    select(SemanticMemoryRecord)
                    .where(SemanticMemoryRecord.user_id == user_id)
                    .order_by(SemanticMemoryRecord.created_at)
                ).all()
            )

    def _skills_from_category(self, category: str) -> list[str]:
        normalized = category.lower()
        mapping = {
            "react": "react",
            "agent": "react",
            "tool": "tool_calling",
            "rag": "rag",
            "memory": "memory",
            "debug": "debugging",
            "test": "testing",
            "evaluation": "interview_expression",
        }
        skills = [skill for marker, skill in mapping.items() if marker in normalized]
        return normalize_skills(skills or ["interview_expression"])
