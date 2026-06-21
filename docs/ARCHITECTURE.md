# Architecture

## Overall Architecture

Devmentor is a local-first learning helper agent. It connects repository ingestion, RAG retrieval, guided learning, tutoring, memory, and interview evaluation behind both FastAPI and Typer CLI surfaces.

```text
User
  |
  | CLI / API
  v
WorkflowService
  |
  +-- RepoLoader / RepoScanner / MarkdownParser / Chunker
  |     |
  |     +-- SQLite: repo metadata and document chunks
  |     +-- Chroma: course_docs, code_docs, interview_qa
  |
  +-- LearningRoutePlanner
  |     |
  |     +-- SQLite: routes, tasks, steps
  |
  +-- LearningGraph (LangGraph)
  |     |
  |     +-- Tutor layer: TheoryTutor, CodeCoach, DebugCoach
  |     +-- SQLite: sessions, step_events
  |     +-- Memory: step results, debug cases, user profile
  |
  +-- InterviewAgent / AnswerEvaluator
        |
        +-- SQLite: interview scores
        +-- Memory: weak_topics and skill profile
```

Runtime entry points:

- API: `devmentor.main:app`
- CLI: `devmentor.cli.app`
- Shared orchestration: `devmentor.services.workflow.WorkflowService`

## Package Boundaries

- `devmentor.repo`: load GitHub/local repositories and scan files.
- `devmentor.rag`: chunk indexing, embeddings, Chroma vector store, retrieval.
- `devmentor.planner`: built-in learning route, task, and step planners.
- `devmentor.agents`: LangGraph state, nodes, routing, and graph runner.
- `devmentor.tutor`: theory, code hint, and debug coaching.
- `devmentor.interview`: question parser, interviewer, evaluator.
- `devmentor.memory`: short-term history, long-term semantic memory, skill profile.
- `devmentor.db`: SQLModel schema and repositories.
- `devmentor.api`: FastAPI routes.
- `devmentor.cli`: Typer commands.
- `devmentor.services`: API/CLI workflow coordination.

## Why LangGraph Is The Main Orchestrator

The learning flow is stateful and branchy. A user may finish a step, be stuck, ask for theory, paste an error log, or request a skip. LangGraph is used because it makes those transitions explicit:

- Nodes are named learning actions: `present_step_node`, `classify_feedback_node`, `debug_node`, `theory_node`, `step_guard_node`, `advance_step_node`.
- Edges encode control policy instead of scattering `if/else` logic across API handlers.
- State is passed as `LearningGraphState`, which keeps session id, current step, feedback type, response, and tutor output together.
- The graph enforces that a step can advance only through `evaluate_step_node` and `step_guard_node`.

MVP evaluation is deterministic and local. Future phases can add richer evaluators, test execution, code diff checks, or LangGraph checkpointers without changing the public CLI/API flow.

## Why RAG And Long-Term Memory Are Separated

RAG and memory answer different questions:

- RAG stores source knowledge from repositories: course docs, code docs, and interview QA.
- Long-term memory stores user-specific learning history: completed steps, debug cases, interview scores, weak topics, and skill profile.

Keeping them separate avoids mixing authoritative course material with personal learning traces.

Chroma separation:

- `course_docs`: course Markdown chunks.
- `code_docs`: Python and notebook-related code chunks.
- `interview_qa`: parsed interview questions and reference answers.
- `user_memory`: important user semantic memories.
- `debug_cases`: reserved for debug-case retrieval.

SQLite separation:

- Source data: `repo_metadata`, `document_chunks`, `interview_questions`.
- Learning state: `learning_routes`, `learning_tasks`, `learning_steps`, `learning_sessions`, `step_events`.
- User memory: `user_skill_profiles`, `user_step_results`, `debug_cases`, `interview_scores`, `semantic_memories`.

## Data Flow

Repository ingestion:

```text
GitHub URL / local path
  -> RepoLoader
  -> RepoScanner
  -> RepoMetadataRepository
  -> SQLite repo_metadata
```

Indexing:

```text
Loaded repo
  -> MarkdownParser
  -> Chunker
  -> SQLite document_chunks
  -> RAGIndexer
  -> Chroma course_docs / code_docs / interview_qa

Extra-Chapter
  -> InterviewParser
  -> SQLite interview_questions
  -> Chroma interview_qa
```

Learning:

```text
goal
  -> LearningRoutePlanner
  -> SQLite learning_routes / learning_tasks / learning_steps
  -> LearningGraph.start_session
  -> SQLite learning_sessions / step_events
```

Feedback:

```text
feedback
  -> classify_feedback_node
  -> done: evaluate_step_node -> step_guard_node -> advance_step_node
  -> error: DebugCoach -> debug case memory
  -> stuck: CodeCoach
  -> confused: TheoryTutor
  -> skip: step_guard_node
```

Interview:

```text
user_id + repo_id
  -> InterviewAgent.next_question
  -> weak_topics + interview_questions
  -> one selected question
  -> AnswerEvaluator
  -> LongTermMemory.record_interview_score
  -> profile update + weak_topics update
```

## State Flow

Session state is persisted in `learning_sessions`:

- `user_id`
- `user_goal`
- `route_id`
- `current_step_index`
- `current_step_id`
- `status`
- `state_json`

Every graph turn writes `step_events`. These events provide an auditable trail:

- `session_started`
- `step_presented`
- `feedback_classified`
- `step_evaluated`
- `debug_tutor_output`
- `code_coach_output`
- `theory_tutor_output`
- `step_guard_checked`
- `step_advanced`
- `memory_updated`
- `turn_ended`

CLI state is intentionally lightweight. `.devmentor_state.json` stores the last `repo_id`, `route_id`, `session_id`, `user_id`, and `question_record_id` so local demo commands can run continuously without manually copying ids.
