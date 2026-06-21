"""Chroma vector store wrapper."""

from pathlib import Path
from typing import Any

import chromadb

DEFAULT_COLLECTIONS = (
    "course_docs",
    "code_docs",
    "interview_qa",
    "user_memory",
    "debug_cases",
)


class ChromaVectorStore:
    """Manage local Chroma collections for Devmentor retrieval."""

    def __init__(
        self,
        persist_directory: str | Path = ".chroma",
        collection_names: tuple[str, ...] = DEFAULT_COLLECTIONS,
    ) -> None:
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_directory))
        self.collection_names = collection_names
        self.ensure_collections()

    def ensure_collections(self) -> None:
        """Create expected collections if they do not exist."""
        for name in self.collection_names:
            self.client.get_or_create_collection(name=name)

    def get_collection(self, name: str):
        """Return a Chroma collection by name."""
        if name not in self.collection_names:
            raise ValueError(f"Unknown Chroma collection: {name}")
        return self.client.get_or_create_collection(name=name)

    def upsert(
        self,
        collection_name: str,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> None:
        """Upsert documents into a Chroma collection."""
        if not ids:
            return
        collection = self.get_collection(collection_name)
        collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=[self._sanitize_metadata(metadata) for metadata in metadatas],
        )

    def query(
        self,
        collection_name: str,
        query_embedding: list[float],
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Query a Chroma collection."""
        collection = self.get_collection(collection_name)
        return collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

    def count(self, collection_name: str) -> int:
        """Return item count for a collection."""
        return self.get_collection(collection_name).count()

    def _sanitize_metadata(self, metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
        sanitized: dict[str, str | int | float | bool] = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, str | int | float | bool):
                sanitized[key] = value
            else:
                sanitized[key] = str(value)
        return sanitized
