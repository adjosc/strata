"""Pluggable L2 semantic cache backends."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from strata.memory.l2_semantic import EmbedderProtocol, MockEmbedder, SemanticCache, SemanticMatch


@runtime_checkable
class SemanticBackend(Protocol):
    """Backend interface for semantic cache storage and retrieval."""

    async def query(
        self,
        text: str,
        *,
        top_k: int = 5,
        threshold: float = 0.78,
        tenant_id: str | None = None,
    ) -> list[SemanticMatch]:
        ...

    async def write(
        self,
        input_text: str,
        response_text: str,
        metadata: dict[str, Any] | None = None,
        *,
        tenant_id: str | None = None,
    ) -> None:
        ...

    async def count(self) -> int:
        ...


class InMemorySemanticBackend:
    """In-memory semantic backend (wraps SemanticCache)."""

    def __init__(
        self,
        embedder: EmbedderProtocol | None = None,
        *,
        tenant_id: str | None = None,
    ) -> None:
        self._tenant_id = tenant_id
        self._caches: dict[str | None, SemanticCache] = {}
        self._embedder = embedder or MockEmbedder()

    def _cache_for(self, tenant_id: str | None) -> SemanticCache:
        key = tenant_id or self._tenant_id
        if key not in self._caches:
            self._caches[key] = SemanticCache(self._embedder)
        return self._caches[key]

    async def query(
        self,
        text: str,
        *,
        top_k: int = 5,
        threshold: float = 0.78,
        tenant_id: str | None = None,
    ) -> list[SemanticMatch]:
        return await self._cache_for(tenant_id).query(text, top_k=top_k, threshold=threshold)

    async def write(
        self,
        input_text: str,
        response_text: str,
        metadata: dict[str, Any] | None = None,
        *,
        tenant_id: str | None = None,
    ) -> None:
        await self._cache_for(tenant_id).write(input_text, response_text, metadata)

    async def count(self) -> int:
        return sum(len(cache._entries) for cache in self._caches.values())  # noqa: SLF001


class QdrantSemanticBackend:
    """Qdrant-backed semantic cache using in-memory Qdrant for tests."""

    def __init__(
        self,
        *,
        collection: str = "strata_l2",
        embedder: EmbedderProtocol | None = None,
        tenant_id: str | None = None,
        url: str | None = None,
    ) -> None:
        self._embedder = embedder or MockEmbedder()
        self._tenant_id = tenant_id
        self._collection = collection
        self._client = self._create_client(url)
        self._ensure_collection()

    def _create_client(self, url: str | None) -> Any:
        from qdrant_client import QdrantClient

        if url:
            return QdrantClient(url=url)
        return QdrantClient(location=":memory:")

    def _ensure_collection(self) -> None:
        from qdrant_client.models import Distance, VectorParams

        collections = {c.name for c in self._client.get_collections().collections}
        if self._collection not in collections:
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(
                    size=self._embedder.dimension,
                    distance=Distance.COSINE,
                ),
            )

    def _tenant_filter(self, tenant_id: str | None) -> str:
        return tenant_id or self._tenant_id or "default"

    async def query(
        self,
        text: str,
        *,
        top_k: int = 5,
        threshold: float = 0.78,
        tenant_id: str | None = None,
    ) -> list[SemanticMatch]:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        vector = await self._embedder.embed(text)
        tenant = self._tenant_filter(tenant_id)
        response = self._client.query_points(
            collection_name=self._collection,
            query=vector,
            limit=top_k,
            query_filter=Filter(
                must=[FieldCondition(key="tenant_id", match=MatchValue(value=tenant))],
            ),
        )
        matches: list[SemanticMatch] = []
        for point in response.points:
            if point.score is None or point.score < threshold:
                continue
            payload = point.payload or {}
            matches.append(
                SemanticMatch(
                    input_text=str(payload.get("input_text", "")),
                    response_text=str(payload.get("response_text", "")),
                    similarity=float(point.score),
                    metadata=dict(payload.get("metadata", {})),
                ),
            )
        return matches

    async def write(
        self,
        input_text: str,
        response_text: str,
        metadata: dict[str, Any] | None = None,
        *,
        tenant_id: str | None = None,
    ) -> None:
        import uuid

        from qdrant_client.models import PointStruct

        vector = await self._embedder.embed(input_text)
        tenant = self._tenant_filter(tenant_id)
        self._client.upsert(
            collection_name=self._collection,
            points=[
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "input_text": input_text,
                        "response_text": response_text,
                        "metadata": dict(metadata or {}),
                        "tenant_id": tenant,
                    },
                ),
            ],
        )

    async def count(self) -> int:
        info = self._client.get_collection(self._collection)
        return int(getattr(info, "points_count", 0) or 0)


async def warm_backend(source: SemanticBackend, target: SemanticBackend) -> int:
    """Copy all entries from source to target (re-embed on write)."""
    if isinstance(source, InMemorySemanticBackend):
        count = 0
        for cache in source._caches.values():  # noqa: SLF001
            for entry in cache._entries:  # noqa: SLF001
                await target.write(entry.input_text, entry.response_text, entry.metadata)
                count += 1
        return count
    return 0
