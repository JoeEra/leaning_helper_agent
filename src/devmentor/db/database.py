"""SQLite database helpers."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from devmentor.core.config import get_settings
from devmentor.db import schema as _schema  # noqa: F401


def get_database_url(database_url: str | None = None) -> str:
    """Return the configured SQLModel database URL."""
    return database_url or get_settings().database_url


def get_engine(database_url: str | None = None) -> Engine:
    """Create a SQLModel engine and ensure local SQLite parents exist."""
    resolved_url = get_database_url(database_url)
    _ensure_sqlite_parent(resolved_url)
    return create_engine(resolved_url)


def init_db(engine: Engine | None = None) -> None:
    """Create Phase 1 tables when they do not already exist."""
    resolved_engine = engine or get_engine()
    SQLModel.metadata.create_all(resolved_engine)
    _apply_sqlite_migrations(resolved_engine)


@contextmanager
def session_scope(engine: Engine | None = None) -> Iterator[Session]:
    """Provide a short-lived SQLModel session."""
    resolved_engine = engine or get_engine()
    with Session(resolved_engine) as session:
        yield session


def _ensure_sqlite_parent(database_url: str) -> None:
    sqlite_prefix = "sqlite:///"
    if not database_url.startswith(sqlite_prefix):
        return

    database_path = database_url.removeprefix(sqlite_prefix)
    if database_path in {":memory:", ""}:
        return

    Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)


def _apply_sqlite_migrations(engine: Engine) -> None:
    """Apply small additive SQLite migrations for local development databases."""
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "learning_sessions" not in table_names:
        return

    columns = {column["name"] for column in inspector.get_columns("learning_sessions")}
    if "user_id" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE learning_sessions "
                    "ADD COLUMN user_id VARCHAR NOT NULL DEFAULT 'default_user'"
                )
            )
