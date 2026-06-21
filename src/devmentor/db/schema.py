"""Database schema for repository metadata and parsed content chunks."""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class RepoMetadata(SQLModel, table=True):
    """SQLite record for a scanned repository."""

    __tablename__ = "repo_metadata"

    id: int | None = Field(default=None, primary_key=True)
    repo_id: str = Field(index=True, unique=True)
    source: str
    local_path: str
    markdown_count: int = 0
    code_count: int = 0
    interview_count: int = 0
    answer_count: int = 0
    faq_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DocumentChunk(SQLModel, table=True):
    """SQLite record for a parsed learning content chunk."""

    __tablename__ = "document_chunks"

    id: str = Field(primary_key=True)
    repo_id: str = Field(index=True)
    source_type: str = Field(index=True)
    source_path: str = Field(index=True)
    title: str
    content: str
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InterviewQuestionRecord(SQLModel, table=True):
    """SQLite record for parsed interview questions and optional answers."""

    __tablename__ = "interview_questions"

    id: str = Field(primary_key=True)
    repo_id: str = Field(index=True)
    source_path: str = Field(index=True)
    answer_source_path: str | None = None
    question_id: str = Field(index=True)
    category: str = Field(index=True)
    question_text: str
    reference_answer: str = ""
    tags_json: str = Field(default="[]")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LearningRouteRecord(SQLModel, table=True):
    """SQLite record for a generated learning route."""

    __tablename__ = "learning_routes"

    id: str = Field(primary_key=True)
    user_goal: str = Field(index=True)
    title: str
    description: str = ""
    status: str = Field(default="READY", index=True)
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LearningTaskRecord(SQLModel, table=True):
    """SQLite record for a route task."""

    __tablename__ = "learning_tasks"

    id: str = Field(primary_key=True)
    route_id: str = Field(index=True)
    title: str
    description: str = ""
    order_index: int = Field(index=True)
    status: str = Field(default="LOCKED", index=True)
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LearningStepRecord(SQLModel, table=True):
    """SQLite record for a task step."""

    __tablename__ = "learning_steps"

    id: str = Field(primary_key=True)
    route_id: str = Field(index=True)
    task_id: str = Field(index=True)
    title: str
    order_index: int = Field(index=True)
    status: str = Field(default="LOCKED", index=True)
    theory_points_json: str = Field(default="[]")
    acceptance_criteria_json: str = Field(default="[]")
    common_mistakes_json: str = Field(default="[]")
    related_sources_json: str = Field(default="[]")
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class LearningSessionRecord(SQLModel, table=True):
    """SQLite record for an active learning session."""

    __tablename__ = "learning_sessions"

    id: str = Field(primary_key=True)
    user_id: str = Field(default="default_user", index=True)
    user_goal: str = Field(index=True)
    route_id: str = Field(index=True)
    current_step_index: int = Field(default=0)
    current_step_id: str
    status: str = Field(default="ACTIVE", index=True)
    state_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StepEventRecord(SQLModel, table=True):
    """SQLite record for step-level workflow events."""

    __tablename__ = "step_events"

    id: str = Field(primary_key=True)
    session_id: str = Field(index=True)
    route_id: str = Field(index=True)
    step_id: str = Field(index=True)
    event_type: str = Field(index=True)
    feedback: str = ""
    payload_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserSkillProfileRecord(SQLModel, table=True):
    """SQLite record for a user's long-term skill profile."""

    __tablename__ = "user_skill_profiles"

    user_id: str = Field(primary_key=True)
    react: float = 0.0
    tool_calling: float = 0.0
    rag: float = 0.0
    memory: float = 0.0
    debugging: float = 0.0
    testing: float = 0.0
    project_expression: float = 0.0
    interview_expression: float = 0.0
    confidence_json: str = Field(default="{}")
    weak_topics_json: str = Field(default="[]")
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserStepResultRecord(SQLModel, table=True):
    """SQLite record for each user step result."""

    __tablename__ = "user_step_results"

    id: str = Field(primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(default="", index=True)
    step_id: str = Field(index=True)
    step_title: str = ""
    passed: bool = Field(default=False, index=True)
    skipped: bool = Field(default=False, index=True)
    skills_json: str = Field(default="[]")
    feedback: str = ""
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DebugCaseRecord(SQLModel, table=True):
    """SQLite record for user debug cases."""

    __tablename__ = "debug_cases"

    id: str = Field(primary_key=True)
    user_id: str = Field(index=True)
    session_id: str = Field(default="", index=True)
    step_id: str = Field(default="", index=True)
    step_title: str = ""
    error_log: str
    resolved: bool = Field(default=False, index=True)
    resolution_notes: str = ""
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InterviewScoreRecord(SQLModel, table=True):
    """SQLite record for interview practice scores."""

    __tablename__ = "interview_scores"

    id: str = Field(primary_key=True)
    user_id: str = Field(index=True)
    question_id: str = Field(index=True)
    category: str = Field(default="", index=True)
    score: float
    skills_json: str = Field(default="[]")
    weak_topics_json: str = Field(default="[]")
    feedback_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SemanticMemoryRecord(SQLModel, table=True):
    """SQLite record for important semantic memory snippets."""

    __tablename__ = "semantic_memories"

    id: str = Field(primary_key=True)
    user_id: str = Field(index=True)
    memory_type: str = Field(index=True)
    content: str
    importance: float = Field(default=0.5, index=True)
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
