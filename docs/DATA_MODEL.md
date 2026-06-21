# Data Model

## Pydantic Models

API request models:

- `LoadRepoRequest`
  - `source`
  - `reuse_existing`
- `IndexRepoRequest`
  - `repo_id`
- `PlanRequest`
  - `repo_id`
  - `goal`
- `StartSessionRequest`
  - `route_id`
  - `goal`
  - `user_id`
- `FeedbackRequest`
  - `session_id`
  - `feedback`
  - `error_log`
- `NextQuestionRequest`
  - `user_id`
  - `repo_id`
  - `learned_topics`
- `SubmitAnswerRequest`
  - `user_id`
  - `question_record_id`
  - `answer`
- `HealthResponse`
  - `status`

Core dataclass models:

- `RepoScanResult`
- `MarkdownDocument`
- `MarkdownSection`
- `Chunk`
- `LearningRoute`
- `LearningTask`
- `LearningStep`
- `TutorResponse`
- `InterviewQuestion`
- `InterviewQuestionPrompt`
- `InterviewAnswerResult`
- `ScoreBreakdown`
- `EvaluationResult`
- `UserSkillProfile`

LangGraph state:

- `LearningGraphState`
  - `session_id`
  - `user_id`
  - `user_goal`
  - `route_id`
  - `current_step_index`
  - `current_step_id`
  - `current_step`
  - `total_steps`
  - `feedback`
  - `feedback_type`
  - `step_passed`
  - `can_advance`
  - `context`
  - `response`
  - `tutor_response`
  - `status`

## SQLite Tables

Source and repository data:

| Table | Purpose |
| --- | --- |
| `repo_metadata` | Loaded repository source, path, file counts. |
| `document_chunks` | Markdown chunks with source metadata. |
| `interview_questions` | Parsed interview questions and optional reference answers. |

Learning route and session data:

| Table | Purpose |
| --- | --- |
| `learning_routes` | Planned learning routes. |
| `learning_tasks` | Tasks inside a route. |
| `learning_steps` | Steps inside tasks, including theory, acceptance criteria, mistakes, sources. |
| `learning_sessions` | Active session pointer and state. |
| `step_events` | Auditable graph and tutor event history. |

Memory and profile data:

| Table | Purpose |
| --- | --- |
| `user_skill_profiles` | Long-term skill scores, confidence, weak topics. |
| `user_step_results` | Each user step result. |
| `debug_cases` | Error logs and resolution status. |
| `interview_scores` | Interview score history and feedback payload. |
| `semantic_memories` | Important memory snippets mirrored to Chroma when useful. |

## Chroma Collections

| Collection | Purpose |
| --- | --- |
| `course_docs` | Course Markdown chunks. |
| `code_docs` | Code-related chunks. |
| `interview_qa` | Interview questions and reference answers. |
| `user_memory` | Important user-specific semantic memory. |
| `debug_cases` | Reserved for debug-case retrieval. |

Embeddings:

- Uses OpenAI-compatible embeddings when API settings are present.
- Falls back to deterministic `HashEmbedding` for local development and tests.

## Memory Design

Short-term memory stores event history:

- step results
- debug cases
- interview scores

Long-term memory updates the user skill profile and writes important semantic memories:

- step passed: related skills `+0.05`
- step failed: related skills `-0.03`
- debug resolved: `debugging +0.04`
- step skipped: related skill confidence `-0.1`
- interview score `>= 80`: related skill `+0.05`
- interview score `< 60`: related skill `-0.05` and add weak topics

Profile skills:

- `react`
- `tool_calling`
- `rag`
- `memory`
- `debugging`
- `testing`
- `project_expression`
- `interview_expression`

`weak_topics` are used by `InterviewAgent` to prioritize future questions.
