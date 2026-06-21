"""Index parsed chunks into local Chroma collections."""

import json
from collections import defaultdict
from typing import Any

from sqlalchemy.engine import Engine

from devmentor.db.repositories import ChunkRepository
from devmentor.db.schema import DocumentChunk
from devmentor.rag.chunker import Chunk
from devmentor.rag.embeddings import EmbeddingProvider, get_embedding_provider
from devmentor.rag.vector_store import ChromaVectorStore


class RAGIndexer:
    """Write Phase 2 chunks into Chroma collections."""

    def __init__(
        self,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        engine: Engine | None = None,
    ) -> None:
        self.vector_store = vector_store or ChromaVectorStore()
        self.embedding_provider = embedding_provider or get_embedding_provider()
        self.chunk_repository = ChunkRepository(engine=engine)

    def index_repo(self, repo_id: str) -> int:
        """Index chunks already stored in SQLite for a repository."""
        records = self.chunk_repository.list_by_repo_id(repo_id)
        chunks = [self._chunk_from_record(record) for record in records]
        return self.index_chunks(chunks)

    def index_chunks(self, chunks: list[Chunk]) -> int:
        """Index chunks into their target Chroma collections."""
        grouped: dict[str, list[Chunk]] = defaultdict(list)
        for chunk in chunks:
            grouped[self.collection_for_chunk(chunk)].append(chunk)

        indexed_count = 0
        for collection_name, collection_chunks in grouped.items():
            documents = [self._document_text(chunk) for chunk in collection_chunks]
            embeddings = self.embedding_provider.embed_texts(documents)
            self.vector_store.upsert(
                collection_name=collection_name,
                ids=[chunk.id for chunk in collection_chunks],
                documents=documents,
                embeddings=embeddings,
                metadatas=[
                    self._metadata_for_chunk(chunk, collection_name)
                    for chunk in collection_chunks
                ],
            )
            indexed_count += len(collection_chunks)

        return indexed_count

    def collection_for_chunk(self, chunk: Chunk) -> str:
        """Return target collection name for a chunk."""
        source_type = chunk.source_type.lower()
        source_path = chunk.source_path.lower()
        title = chunk.title.lower()

        if source_type == "code" or source_path.endswith((".py", ".ipynb")):
            return "code_docs"
        if source_type in {"interview", "interview_qa"}:
            return "interview_qa"
        if source_type == "extra_chapter" and any(
            marker in f"{source_path} {title}"
            for marker in ["interview", "answer", "faq", "面试", "答案", "参考答案"]
        ):
            return "interview_qa"
        return "course_docs"

    def _document_text(self, chunk: Chunk) -> str:
        heading_path = chunk.metadata.get("heading_path")
        if heading_path:
            return f"{heading_path}\n\n{chunk.content}"
        return chunk.content

    def _metadata_for_chunk(
        self,
        chunk: Chunk,
        collection_name: str,
    ) -> dict[str, Any]:
        return {
            **chunk.metadata,
            "chunk_id": chunk.id,
            "repo_id": chunk.repo_id,
            "source_type": chunk.source_type,
            "source_path": chunk.source_path,
            "title": chunk.title,
            "collection": collection_name,
        }

    def _chunk_from_record(self, record: DocumentChunk) -> Chunk:
        metadata = json.loads(record.metadata_json or "{}")
        return Chunk(
            id=record.id,
            repo_id=record.repo_id,
            source_type=record.source_type,
            source_path=record.source_path,
            title=record.title,
            content=record.content,
            metadata=metadata,
        )
