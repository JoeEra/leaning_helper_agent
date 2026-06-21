"""Database setup placeholders."""

from sqlmodel import SQLModel


class Database:
    """Phase 0 database boundary placeholder."""

    metadata = SQLModel.metadata

    def connect(self) -> None:
        """Connect to the database in a later phase."""
        raise NotImplementedError("Database connection will be implemented in a later phase.")
