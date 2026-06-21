# AGENTS.md

## Project

Devmentor is a learning helper agent. Phase 0 establishes the project skeleton and core tooling only.

## Current Scope

- Keep business logic minimal.
- Prefer TODO placeholders over incomplete implementations.
- Keep commands runnable:
  - `pip install -e ".[dev]"`
  - `pytest`
  - `ruff check`
  - `python -m devmentor.cli.app --help`
  - `uvicorn devmentor.main:app --reload`

## Conventions

- Source code lives under `src/devmentor`.
- Tests live under `tests`.
- Use FastAPI for the HTTP app.
- Use Typer and Rich for the CLI.
- Use SQLModel/Pydantic for data models and settings.
- LangGraph and Chroma integrations should remain as placeholders until later phases.

## Notes for Future Agents

- Avoid introducing complex agent workflows during Phase 0.
- Add tests with each meaningful behavior change.
- Run `pytest` and `ruff check` before handing off.
