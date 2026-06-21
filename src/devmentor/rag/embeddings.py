"""Embedding providers for retrieval indexing."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from abc import ABC, abstractmethod
from urllib import error, request

from devmentor.core.config import get_settings


class EmbeddingProvider(ABC):
    """Interface for embedding text batches."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return embedding vector dimension."""

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts."""

    def embed_query(self, query: str) -> list[float]:
        """Embed a single query."""
        return self.embed_texts([query])[0]


class HashEmbedding(EmbeddingProvider):
    """Deterministic local embedding for tests and offline development."""

    def __init__(self, dimension: int = 384) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        """Return embedding vector dimension."""
        return self._dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed text by hashing normalized tokens into a sparse vector."""
        return [self._embed_text(text) for text in texts]

    def _embed_text(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        tokens = self._tokens(text)
        if not tokens:
            return vector

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]

    def _tokens(self, text: str) -> list[str]:
        normalized = text.lower()
        words = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", normalized)
        token_stream: list[str] = []
        for word in words:
            token_stream.append(word)
            if len(word) > 4:
                token_stream.extend(word[index : index + 4] for index in range(len(word) - 3))
        return token_stream


class FakeEmbedding(HashEmbedding):
    """Named test embedding alias."""


class OpenAICompatibleEmbedding(EmbeddingProvider):
    """OpenAI-compatible embedding provider using the embeddings HTTP API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "text-embedding-3-small",
        dimension: int = 1536,
        timeout_seconds: int = 60,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._dimension = dimension
        self.timeout_seconds = timeout_seconds

    @property
    def dimension(self) -> int:
        """Return expected embedding vector dimension."""
        return self._dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed texts with an OpenAI-compatible endpoint."""
        payload = json.dumps({"model": self.model, "input": texts}).encode("utf-8")
        http_request = request.Request(
            f"{self.base_url}/embeddings",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with request.urlopen(http_request, timeout=self.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except error.URLError as exc:
            raise RuntimeError("Embedding request failed") from exc

        sorted_items = sorted(data["data"], key=lambda item: item["index"])
        embeddings = [item["embedding"] for item in sorted_items]
        if embeddings:
            self._dimension = len(embeddings[0])
        return embeddings


def get_embedding_provider() -> EmbeddingProvider:
    """Return configured embedding provider, falling back to local hash embeddings."""
    settings = get_settings()
    api_key = settings.openai_api_key or os.getenv("OPENAI_API_KEY")
    if api_key:
        return OpenAICompatibleEmbedding(
            api_key=api_key,
            base_url=settings.openai_base_url,
            model=settings.embedding_model,
        )
    return HashEmbedding()
