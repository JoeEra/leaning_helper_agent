# Development Plan

## Phase 0: Project Skeleton And Base Configuration

Goal:

- Create project skeleton and tooling.

Deliverables:

- `pyproject.toml`
- FastAPI app
- Typer CLI
- `.env.example`
- `AGENTS.md`
- `README.md`
- initial docs
- pytest and ruff setup

Acceptance:

- `pip install -e ".[dev]"` succeeds.
- `pytest` succeeds.
- `ruff check` succeeds.
- `python -m devmentor.cli.app --help` succeeds.
- `uvicorn devmentor.main:app --reload` starts.

## Phase 1: RepoLoader And RepoScanner

Goal:

- Load GitHub URLs or local paths.
- Clone GitHub repos into `data/repos/{repo_id}`.
- Scan Markdown, Python, and Notebook files.
- Identify README, docs, code, Extra-Chapter, interview, answer, and FAQ files.
- Save repo metadata to SQLite.

Deliverables:

- `src/devmentor/repo/loader.py`
- `src/devmentor/repo/scanner.py`
- `src/devmentor/db/database.py`
- `src/devmentor/db/schema.py`
- `src/devmentor/db/repositories.py`
- `tests/test_repo_loader.py`

Acceptance:

- Loads hello-agents or a local equivalent.
- Detects README/README_EN.
- Detects docs Markdown.
- Detects Extra-Chapter interview and answer files.
- `pytest tests/test_repo_loader.py` passes.

## Phase 2: MarkdownParser And Chunker

Goal:

- Parse Markdown files.
- Split content by heading hierarchy.
- Preserve heading path and source metadata.
- Save chunks to SQLite.
- Keep vector store out of scope.

Deliverables:

- `src/devmentor/repo/markdown_parser.py`
- `src/devmentor/rag/chunker.py`
- `tests/test_markdown_parser.py`
- `tests/test_chunker.py`

Acceptance:

- Parses hello-agents README.
- Parses docs chapters.
- Parses Extra-Chapter interview files.
- Chunks include source metadata.
- `pytest` passes.

## Phase 3: RAG Indexer And Retriever

Goal:

- Use Chroma as local vector store.
- Create collections: `course_docs`, `code_docs`, `interview_qa`, `user_memory`, `debug_cases`.
- Index Phase 2 chunks into target collections.
- Support metadata filters.
- Provide `search(query, repo_id, collection, top_k)`.

Deliverables:

- `src/devmentor/rag/embeddings.py`
- `src/devmentor/rag/vector_store.py`
- `src/devmentor/rag/indexer.py`
- `src/devmentor/rag/retriever.py`

Acceptance:

- Indexes hello-agents chunks into Chroma.
- Retrieves relevant ReAct Agent chunks.
- Retrieves relevant Memory/RAG chunks.
- Supports source type filtering.
- Tests do not require a real external embedding API.
- `pytest` passes.

## Phase 4: InterviewParser

Goal:

- Parse Extra-Chapter interview question summary files.
- Parse reference answer files.
- Match questions and answers by number when possible.
- Save interview QA to SQLite.
- Index interview QA into Chroma.

Deliverables:

- `src/devmentor/interview/question_parser.py`
- `tests/test_interview_parser.py`

Acceptance:

- Parses at least 50 interview questions.
- Matches at least some reference answers.
- Every question has category and tags.
- `interview_qa` collection is searchable.
- `pytest` passes.

## Phase 5: LearningRoute, TaskPlanner, StepPlanner

Goal:

- Generate a learning route from `user_goal`.
- MVP built-in route: `学习 ReAct 并实现最小 Agent`.
- Route contains tasks and at least 12 steps.
- Each step includes acceptance criteria, theory points, common mistakes, and related sources.
- Save route/task/step to SQLite.

Deliverables:

- `src/devmentor/planner/course_planner.py`
- `src/devmentor/planner/task_planner.py`
- `src/devmentor/planner/step_planner.py`
- `tests/test_task_planner.py`

Acceptance:

- Input goal returns a route.
- Route contains at least 1 task and 12 steps.
- First step status is `READY`; other steps are `LOCKED`.
- Each step has acceptance criteria.
- `pytest` passes.

## Phase 6: LangGraph Main Flow

Goal:

- Implement controlled learning flow with LangGraph.
- Support start session, present current step, process feedback, route to nodes, advance only after passing, and persist state/events.

Deliverables:

- `src/devmentor/agents/state.py`
- `src/devmentor/agents/nodes.py`
- `src/devmentor/agents/router.py`
- `src/devmentor/agents/graph.py`
- `tests/test_graph_flow.py`

Acceptance:

- Start session returns first step.
- `我完成了` advances.
- `我报错了` routes to debug.
- `我不理解` routes to theory.
- `我想跳过` routes to guard.
- Not-passed steps cannot advance.
- `pytest` passes.

## Phase 7: Tutor Layer

Goal:

- Add TheoryTutor, CodeCoach, and DebugCoach.
- Return structured outputs.
- Write tutor outputs into `step_events`.
- Support no-LLM fallback mode and fake LLM tests.

Deliverables:

- `src/devmentor/tutor/theory_tutor.py`
- `src/devmentor/tutor/code_coach.py`
- `src/devmentor/tutor/debug_coach.py`
- `src/devmentor/prompts/*.md`
- `tests/test_tutors.py`

Acceptance:

- Confused ReAct user receives ReAct explanation.
- Stuck user receives hints, not full answer.
- Error log produces debug plan.
- Output references current step.
- `pytest` passes.

## Phase 8: Memory And UserSkillProfile

Goal:

- Save step results, debug cases, interview scores.
- Update long-term skill profile.
- Write important semantic memories to Chroma `user_memory`.
- Support `GET /profile/{user_id}`.

Deliverables:

- `src/devmentor/memory/short_term.py`
- `src/devmentor/memory/long_term.py`
- `src/devmentor/memory/profile.py`
- `src/devmentor/api/routes_profile.py`
- `tests/test_memory.py`

Acceptance:

- Completed step updates profile.
- Debug case history is saved.
- Interview score updates profile.
- `weak_topics` can be used by interview flow.
- `pytest` passes.

## Phase 9: InterviewAgent And Evaluator

Goal:

- Enter interview mode after all steps.
- Select questions based on learned content and weak topics.
- Ask one question at a time.
- Score user answer.
- Return reference answer, missing points, improved answer, and follow-up questions.
- Save score to long-term memory.

Deliverables:

- `src/devmentor/interview/interviewer.py`
- `src/devmentor/interview/evaluator.py`
- `src/devmentor/api/routes_interview.py`
- `tests/test_evaluator.py`

Acceptance:

- Selects questions from hello-agents interview QA.
- Accepts user answer.
- Outputs score from 0 to 100.
- Outputs improvement suggestions.
- Updates profile.
- `pytest` passes.

## Phase 10: API And CLI Closed Loop

Goal:

- Expose all core features through API and CLI.
- Let users run from repo loading to interview scoring.
- Document a complete demo.

Deliverables:

- `src/devmentor/main.py`
- `src/devmentor/api/*.py`
- `src/devmentor/cli/app.py`
- `src/devmentor/services/workflow.py`
- `README.md`

Acceptance:

- CLI can run complete flow:
  - `devmentor load`
  - `devmentor index`
  - `devmentor plan`
  - `devmentor start`
  - `devmentor feedback`
  - `devmentor interview start`
  - `devmentor interview answer`
- API can run complete flow:
  - `/repos/load`
  - `/repos/index`
  - `/plans`
  - `/sessions/start`
  - `/sessions/feedback`
  - `/interview/next-question`
  - `/interview/answer`
  - `/profile/{user_id}`
- README includes clear CLI and API demos.
- `pytest` passes.
