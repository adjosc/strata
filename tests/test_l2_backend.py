"""Tests for L2 semantic backends."""

from __future__ import annotations

import pytest

from strata.memory.l2_backend import InMemorySemanticBackend, QdrantSemanticBackend, warm_backend


async def test_in_memory_backend_query_write() -> None:
    backend = InMemorySemanticBackend()
    await backend.write("hello world", "greeting response", {})
    hits = await backend.query("hello", top_k=1, threshold=0.3)
    assert hits


async def test_tenant_isolation_in_memory() -> None:
    backend = InMemorySemanticBackend()
    await backend.write("secret a", "tenant a answer", {}, tenant_id="tenant_a")
    await backend.write("secret b", "tenant b answer", {}, tenant_id="tenant_b")
    hits_a = await backend.query("secret", top_k=1, threshold=0.0, tenant_id="tenant_a")
    assert hits_a[0].response_text == "tenant a answer"


@pytest.mark.skipif(
    not __import__("importlib").util.find_spec("qdrant_client"),
    reason="qdrant-client not installed",
)
async def test_qdrant_in_memory_mode() -> None:
    backend = QdrantSemanticBackend()
    await backend.write("qdrant test", "qdrant response", {}, tenant_id="t1")
    hits = await backend.query("qdrant", top_k=1, threshold=0.0, tenant_id="t1")
    assert hits
    assert await backend.count() >= 1


async def test_warm_backend_migration() -> None:
    source = InMemorySemanticBackend()
    target = InMemorySemanticBackend()
    await source.write("migrate me", "migrated", {})
    count = await warm_backend(source, target)
    assert count == 1
    hits = await target.query("migrate", top_k=1, threshold=0.0)
    assert hits
