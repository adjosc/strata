"""L2 semantic cache — vector similarity over prior question-answer pairs."""

from __future__ import annotations

import hashlib
import heapq
import math
import re
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class SemanticMatch(BaseModel):
    """A semantic cache hit above the similarity threshold."""

    input_text: str
    response_text: str
    similarity: float
    metadata: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class EmbedderProtocol(Protocol):
    """Pluggable text embedder for semantic retrieval."""

    dimension: int

    async def embed(self, text: str) -> list[float]:
        """Return an embedding vector for the given text."""


class MockEmbedder:
    """Hashed token-bag embedder for tests and local development."""

    dimension = 128

    def __init__(self) -> None:
        self._cache: dict[str, list[float]] = {}

    async def embed(self, text: str) -> list[float]:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        vector = [0.0] * self.dimension
        if not tokens:
            self._cache[text] = vector
            return vector
        for token in tokens:
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            self._cache[text] = vector
            return vector
        normalized = [value / norm for value in vector]
        self._cache[text] = normalized
        return normalized


@dataclass
class _CacheEntry:
    input_text: str
    response_text: str
    metadata: dict[str, Any]
    embedding: list[float]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True))


def _bucket_key(text: str, *, buckets: int = 512) -> int:
    digest = hashlib.sha256(text.encode()).hexdigest()
    return int(digest[:8], 16) % buckets


class SemanticCache:
    """In-memory semantic cache with cosine-similarity retrieval."""

    def __init__(self, embedder: EmbedderProtocol | None = None, *, buckets: int = 512) -> None:
        self._embedder = embedder or MockEmbedder()
        self._entries: list[_CacheEntry] = []
        self._bucket_count = buckets
        self._buckets: list[list[int]] = [[] for _ in range(buckets)]

    async def query(
        self,
        text: str,
        *,
        top_k: int = 5,
        threshold: float = 0.78,
    ) -> list[SemanticMatch]:
        """Return matches above the similarity threshold."""
        if not self._entries:
            return []
        query_embedding = await self._embedder.embed(text)
        ranked: list[tuple[float, int, _CacheEntry]] = []
        candidate_indices = self._candidate_indices(text)
        for index in candidate_indices:
            entry = self._entries[index]
            similarity = _cosine_similarity(query_embedding, entry.embedding)
            if similarity >= threshold:
                item = (similarity, index, entry)
                if len(ranked) < top_k:
                    heapq.heappush(ranked, item)
                elif similarity > ranked[0][0]:
                    heapq.heapreplace(ranked, item)
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [
            SemanticMatch(
                input_text=entry.input_text,
                response_text=entry.response_text,
                similarity=similarity,
                metadata=dict(entry.metadata),
            )
            for similarity, _index, entry in ranked
        ]

    async def write(
        self,
        input_text: str,
        response_text: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store a new cache entry."""
        embedding = await self._embedder.embed(input_text)
        index = len(self._entries)
        self._entries.append(
            _CacheEntry(
                input_text=input_text,
                response_text=response_text,
                metadata=dict(metadata or {}),
                embedding=embedding,
            ),
        )
        self._buckets[_bucket_key(input_text, buckets=self._bucket_count)].append(index)

    def _candidate_indices(self, text: str) -> list[int]:
        bucket = _bucket_key(text, buckets=self._bucket_count)
        indices = list(self._buckets[bucket])
        for offset in (-1, 1):
            indices.extend(self._buckets[(bucket + offset) % self._bucket_count])
        if indices:
            return indices
        return list(range(len(self._entries)))

    def clear(self) -> None:
        """Remove all cached entries."""
        self._entries.clear()
        self._buckets = [[] for _ in range(self._bucket_count)]
