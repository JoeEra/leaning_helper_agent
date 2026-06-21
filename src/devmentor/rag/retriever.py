"""Retrieve relevant chunks from Chroma collections."""

import re
from dataclasses import dataclass, field
from typing import Any

from devmentor.rag.embeddings import EmbeddingProvider, get_embedding_provider
from devmentor.rag.vector_store import ChromaVectorStore


@dataclass(frozen=True)
class SearchResult:
    """Retriever search result."""

    id: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float | None = None


class Retriever:
    """Search local Chroma collections."""

    def __init__(
        self,
        vector_store: ChromaVectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.vector_store = vector_store or ChromaVectorStore()
        self.embedding_provider = embedding_provider or get_embedding_provider()

    def search(
        self,
        query: str,
        repo_id: str,
        collection: str = "course_docs",
        top_k: int = 5,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """Search a collection with repo and optional metadata filters."""
        query_embedding = self.embedding_provider.embed_query(query)
        where = self._build_where(repo_id=repo_id, metadata_filter=metadata_filter)
        raw_results = self.vector_store.query(
            collection_name=collection,
            query_embedding=query_embedding,
            top_k=max(top_k * 5, 20),
            where=where,
        )
        return self._rerank(query=query, results=self._normalize_results(raw_results))[:top_k]

    def _build_where(
        self,
        repo_id: str,
        metadata_filter: dict[str, Any] | None,
    ) -> dict[str, Any]:
        clauses: list[dict[str, Any]] = [{"repo_id": repo_id}]
        if metadata_filter:
            clauses.extend({key: value} for key, value in metadata_filter.items())
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    def _normalize_results(self, raw_results: dict[str, Any]) -> list[SearchResult]:
        ids = raw_results.get("ids", [[]])[0]
        documents = raw_results.get("documents", [[]])[0]
        metadatas = raw_results.get("metadatas", [[]])[0]
        distances = raw_results.get("distances", [[]])[0]

        results: list[SearchResult] = []
        for index, result_id in enumerate(ids):
            distance = distances[index] if index < len(distances) else None
            score = None if distance is None else 1.0 / (1.0 + distance)
            results.append(
                SearchResult(
                    id=result_id,
                    content=documents[index],
                    metadata=metadatas[index],
                    score=score,
                )
            )
        return results

    def _rerank(self, query: str, results: list[SearchResult]) -> list[SearchResult]:
        query_tokens = set(self._tokens(query))
        if not query_tokens:
            return results

        def score(result: SearchResult) -> float:
            haystack = " ".join(
                [
                    result.content,
                    str(result.metadata.get("title", "")),
                    str(result.metadata.get("heading_path", "")),
                    str(result.metadata.get("source_path", "")),
                ]
            )
            result_tokens = set(self._tokens(haystack))
            lexical_score = len(query_tokens & result_tokens) / len(query_tokens)
            vector_score = result.score or 0.0
            return lexical_score * 2.0 + vector_score

        return sorted(results, key=score, reverse=True)

    def _tokens(self, text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", text.lower())
